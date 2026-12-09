import gzip
import json
import time

import boto3

from troposphere import Ref
from troposphere.cloudtrail import DataResource, EventSelector, Trail
from troposphere.s3 import Bucket, BucketPolicy

from q2_s3 import STACK_NAME, TEMPLATE_PATH, deploy, get_or_create_kms_key
from q3_3_1_replication import ROLE_NAME, build_replication_template

TRAIL_NAME = "polystudent-trail-tp4"
TEST_KEY = "cloudtrail-test.txt"


def build_cloudtrail_template(bucket, back_bucket, trail_bucket, kms_arn, role_arn, account):
    t = build_replication_template(bucket, back_bucket, kms_arn, role_arn)

    logs = t.add_resource(Bucket("TrailBucket", BucketName=trail_bucket))

    policy = t.add_resource(BucketPolicy(
        "TrailBucketPolicy",
        Bucket=Ref(logs),
        PolicyDocument={
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Effect": "Allow",
                    "Principal": {"Service": "cloudtrail.amazonaws.com"},
                    "Action": "s3:GetBucketAcl",
                    "Resource": f"arn:aws:s3:::{trail_bucket}",
                },
                {
                    "Effect": "Allow",
                    "Principal": {"Service": "cloudtrail.amazonaws.com"},
                    "Action": "s3:PutObject",
                    "Resource": f"arn:aws:s3:::{trail_bucket}/AWSLogs/{account}/*",
                    "Condition": {"StringEquals": {"s3:x-amz-acl": "bucket-owner-full-control"}},
                },
            ],
        },
    ))

    t.add_resource(Trail(
        "PolystudentTrail",
        DependsOn=policy,
        TrailName=TRAIL_NAME,
        S3BucketName=Ref(logs),
        IsLogging=True,
        EventSelectors=[
            EventSelector(
                IncludeManagementEvents=False,
                ReadWriteType="WriteOnly",
                DataResources=[
                    DataResource(Type="AWS::S3::Object", Values=[f"arn:aws:s3:::{bucket}/"])
                ],
            )
        ],
    ))
    return t


def read_trail_events(s3, trail_bucket, account, bucket, seen_files):
    events = []
    prefix = f"AWSLogs/{account}/CloudTrail/"
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=trail_bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            if obj["Key"] in seen_files or not obj["Key"].endswith(".json.gz"):
                continue
            seen_files.add(obj["Key"])
            body = s3.get_object(Bucket=trail_bucket, Key=obj["Key"])["Body"].read()
            if body[:2] == b"\x1f\x8b":
                body = gzip.decompress(body)
            if not body.strip():
                continue
            for rec in json.loads(body)["Records"]:
                params = rec.get("requestParameters") or {}
                if params.get("bucketName") == bucket:
                    events.append((rec["eventTime"], rec["eventName"], params.get("key")))
    return events


def print_proof(session, bucket, trail_bucket, account):
    print("\n========== PROOF ==========")
    ct = session.client("cloudtrail")
    print("Trail logging:", ct.get_trail_status(Name=TRAIL_NAME)["IsLogging"])
    selectors = ct.get_event_selectors(TrailName=TRAIL_NAME)["EventSelectors"]
    print("Event selectors:", json.dumps(selectors, indent=2))

    s3 = session.client("s3")
    s3.put_object(Bucket=bucket, Key=TEST_KEY, Body=b"version 1")
    s3.put_object(Bucket=bucket, Key=TEST_KEY, Body=b"version 2 (modified)")
    s3.delete_object(Bucket=bucket, Key=TEST_KEY)
    print(f"Created, modified and deleted s3://{bucket}/{TEST_KEY}")
    print("Waiting for CloudTrail to deliver the logs (usually 5-15 min)...")

    seen_files, found = set(), []
    for _ in range(40):
        time.sleep(30)
        found += read_trail_events(s3, trail_bucket, account, bucket, seen_files)
        names = {name for _, name, key in found if key == TEST_KEY}
        print(f"  events found for {TEST_KEY}: {sorted(names) or 'none yet'}")
        if {"PutObject", "DeleteObject"} <= names:
            break

    print("\nLogged object activity on the bucket:")
    for event_time, name, key in sorted(found):
        print(f"  {event_time}  {name:<15} {key}")


def main():
    session = boto3.Session()
    account = session.client("sts").get_caller_identity()["Account"]
    bucket = f"polystudents3-{account}"
    back_bucket = f"polystudents3-back-{account}"
    trail_bucket = f"polystudent-trail-logs-{account}"
    kms_arn = get_or_create_kms_key(session.client("kms"))
    role_arn = f"arn:aws:iam::{account}:role/{ROLE_NAME}"
    print(f"[+] Monitored bucket: {bucket}  Log bucket: {trail_bucket}")

    template = build_cloudtrail_template(bucket, back_bucket, trail_bucket, kms_arn, role_arn, account)
    body = template.to_json()
    with open(TEMPLATE_PATH, "w") as f:
        f.write(body)
    print(f"[+] Template written to {TEMPLATE_PATH}")

    deploy(session.client("cloudformation"), body)
    print(f"[+] Stack {STACK_NAME} updated with CloudTrail")
    print_proof(session, bucket, trail_bucket, account)


if __name__ == "__main__":
    main()
