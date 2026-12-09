import argparse
import json
import os

import boto3

from troposphere import Output, Ref, Template
from troposphere.s3 import (
    Bucket,
    BucketEncryption,
    PublicAccessBlockConfiguration,
    ServerSideEncryptionByDefault,
    ServerSideEncryptionRule,
    VersioningConfiguration,
)

STACK_NAME = "polystudent-s3-stack"
KMS_ALIAS = "alias/polystudent-kms1"
TEMPLATE_PATH = os.path.join("polylab", "s3.json")


def build_template(bucket_name: str, kms_key_arn: str) -> Template:
    t = Template()
    t.set_version("2010-09-09")
    t.set_description("S3 bucket")

    bucket = t.add_resource(Bucket(
        "S3Bucket",
        DeletionPolicy="Retain",
        BucketName=bucket_name,
        AccessControl="Private",
        PublicAccessBlockConfiguration=PublicAccessBlockConfiguration(
            BlockPublicAcls=True,
            BlockPublicPolicy=True,
            IgnorePublicAcls=True,
            RestrictPublicBuckets=True,
        ),
        BucketEncryption=BucketEncryption(
            ServerSideEncryptionConfiguration=[
                ServerSideEncryptionRule(
                    ServerSideEncryptionByDefault=ServerSideEncryptionByDefault(
                        SSEAlgorithm="aws:kms",
                        KMSMasterKeyID=kms_key_arn,
                    )
                )
            ]
        ),
        VersioningConfiguration=VersioningConfiguration(Status="Enabled"),
    ))

    t.add_output(Output("S3Bucket", Description="Bucket Created! ;)", Value=Ref(bucket)))
    return t


def get_or_create_kms_key(kms) -> str:
    try:
        return kms.describe_key(KeyId=KMS_ALIAS)["KeyMetadata"]["Arn"]
    except kms.exceptions.NotFoundException:
        print(f"[i] {KMS_ALIAS} not found, creating it...")
        arn = kms.create_key(Description="polystudent-kms1 (INF8102 TP4)")["KeyMetadata"]["Arn"]
        kms.create_alias(AliasName=KMS_ALIAS, TargetKeyId=arn)
        return arn


def deploy(cfn, template_body: str) -> None:
    try:
        status = cfn.describe_stacks(StackName=STACK_NAME)["Stacks"][0]["StackStatus"]
        exists = True
    except cfn.exceptions.ClientError:
        exists = False

    if exists and status in ("ROLLBACK_COMPLETE", "ROLLBACK_FAILED", "DELETE_FAILED"):
        print(f"[i] Previous attempt failed ({status}), deleting stack {STACK_NAME}...")
        cfn.delete_stack(StackName=STACK_NAME)
        cfn.get_waiter("stack_delete_complete").wait(StackName=STACK_NAME)
        exists = False

    try:
        if exists:
            print(f"[i] Updating stack {STACK_NAME}...")
            cfn.update_stack(StackName=STACK_NAME, TemplateBody=template_body)
            cfn.get_waiter("stack_update_complete").wait(StackName=STACK_NAME)
        else:
            print(f"[i] Creating stack {STACK_NAME}...")
            cfn.create_stack(StackName=STACK_NAME, TemplateBody=template_body)
            cfn.get_waiter("stack_create_complete").wait(StackName=STACK_NAME)
    except cfn.exceptions.ClientError as e:
        if "No updates are to be performed" in str(e):
            print("[i] Stack already up to date.")
        else:
            raise


def print_proof(s3, cfn, bucket: str) -> None:
    print("\n========== PROOF ==========")
    outputs = cfn.describe_stacks(StackName=STACK_NAME)["Stacks"][0].get("Outputs", [])
    for o in outputs:
        print(f"Stack output {o['OutputKey']}: {o['OutputValue']}")
    enc = s3.get_bucket_encryption(Bucket=bucket)["ServerSideEncryptionConfiguration"]
    print("Encryption:", json.dumps(enc["Rules"], indent=2))
    print("Versioning:", s3.get_bucket_versioning(Bucket=bucket).get("Status"))
    pab = s3.get_public_access_block(Bucket=bucket)["PublicAccessBlockConfiguration"]
    print("Public access block:", pab)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bucket", help="bucket name (default: polystudents3-<account id>)")
    args = ap.parse_args()
    os.makedirs("polylab", exist_ok=True)

    session = boto3.Session()
    account = session.client("sts").get_caller_identity()["Account"]
    print(f"[i] Account {account}, region {session.region_name}")
    bucket = args.bucket or f"polystudents3-{account}"
    kms_arn = get_or_create_kms_key(session.client("kms"))
    print(f"[+] KMS key: {kms_arn}")

    body = build_template(bucket, kms_arn).to_json()
    with open(TEMPLATE_PATH, "w") as f:
        f.write(body)
    print(f"[+] Template written to {TEMPLATE_PATH}")

    cfn = session.client("cloudformation")
    deploy(cfn, body)
    print(f"[+] Bucket {bucket} deployed")
    print_proof(session.client("s3"), cfn, bucket)


if __name__ == "__main__":
    main()
