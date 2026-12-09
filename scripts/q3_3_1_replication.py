import time

import boto3

from troposphere import GetAtt
from troposphere.s3 import (
    Bucket,
    DeleteMarkerReplication,
    EncryptionConfiguration,
    ReplicationConfiguration,
    ReplicationConfigurationRules,
    ReplicationConfigurationRulesDestination,
    ReplicationRuleFilter,
    SourceSelectionCriteria,
    SseKmsEncryptedObjects,
)

from q2_s3 import STACK_NAME, TEMPLATE_PATH, build_template, deploy, get_or_create_kms_key

ROLE_NAME = "LabRole"
TEST_KEY = "replication-test.txt"


def build_replication_template(bucket: str, back_bucket: str, kms_arn: str, role_arn: str):
    t = build_template(bucket, kms_arn)
    source = t.resources["S3Bucket"]

    props = dict(source.properties)
    props["BucketName"] = back_bucket
    back = t.add_resource(Bucket("S3BucketBack", DeletionPolicy="Retain", **props))

    source.ReplicationConfiguration = ReplicationConfiguration(
        Role=role_arn,
        Rules=[
            ReplicationConfigurationRules(
                Id="ReplicateAllToBack",
                Status="Enabled",
                Priority=1,
                Filter=ReplicationRuleFilter(Prefix=""),
                DeleteMarkerReplication=DeleteMarkerReplication(Status="Enabled"),
                SourceSelectionCriteria=SourceSelectionCriteria(
                    SseKmsEncryptedObjects=SseKmsEncryptedObjects(Status="Enabled")
                ),
                Destination=ReplicationConfigurationRulesDestination(
                    Bucket=GetAtt(back, "Arn"),
                    EncryptionConfiguration=EncryptionConfiguration(ReplicaKmsKeyID=kms_arn),
                ),
            )
        ],
    )
    return t


def print_proof(s3, bucket: str, back_bucket: str) -> None:
    print("\n========== PROOF ==========")
    rule = s3.get_bucket_replication(Bucket=bucket)["ReplicationConfiguration"]["Rules"][0]
    print(f"Replication rule '{rule['ID']}': {rule['Status']} -> {rule['Destination']['Bucket']}")

    s3.put_object(Bucket=bucket, Key=TEST_KEY, Body=b"INF8102 TP4 replication test")
    print(f"Uploaded s3://{bucket}/{TEST_KEY}, waiting for replication...")

    status = None
    for _ in range(40):
        status = s3.head_object(Bucket=bucket, Key=TEST_KEY).get("ReplicationStatus")
        print(f"  source ReplicationStatus: {status}")
        if status in ("COMPLETED", "FAILED"):
            break
        time.sleep(15)

    if status == "COMPLETED":
        s3.head_object(Bucket=back_bucket, Key=TEST_KEY)
        print(f"Replica found in s3://{back_bucket}/{TEST_KEY}")


def main() -> None:
    session = boto3.Session()
    account = session.client("sts").get_caller_identity()["Account"]
    bucket = f"polystudents3-{account}"
    back_bucket = f"polystudents3-back-{account}"
    kms_arn = get_or_create_kms_key(session.client("kms"))
    role_arn = f"arn:aws:iam::{account}:role/{ROLE_NAME}"
    print(f"[+] Source: {bucket}  Destination: {back_bucket}")
    print(f"[+] Replication role: {role_arn}")

    body = build_replication_template(bucket, back_bucket, kms_arn, role_arn).to_json()
    with open(TEMPLATE_PATH, "w") as f:
        f.write(body)
    print(f"[+] Template written to {TEMPLATE_PATH}")

    deploy(session.client("cloudformation"), body)
    print(f"[+] Stack {STACK_NAME} updated with replication")
    print_proof(session.client("s3"), bucket, back_bucket)


if __name__ == "__main__":
    main()
