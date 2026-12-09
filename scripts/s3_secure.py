# INF8102 - TP4
# Configuration S3 securisee
# Matricules : 1562949-2560285

import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
BUCKET_NAME = "polystudents3-tp4-1562949-2560285"
KMS_KEY_ID = "131c0e36-0827-44fc-adc7-67d24caa9cfb"

s3 = boto3.client("s3", region_name=REGION)
kms = boto3.client("kms", region_name=REGION)


def get_kms_arn():
    response = kms.describe_key(KeyId=KMS_KEY_ID)
    metadata = response["KeyMetadata"]

    if metadata["KeySpec"] != "SYMMETRIC_DEFAULT":
        raise RuntimeError("La cle KMS selectionnee n'est pas symetrique.")

    return metadata["Arn"]


def bucket_exists():
    try:
        s3.head_bucket(Bucket=BUCKET_NAME)
        return True
    except ClientError:
        return False


def create_bucket():
    if bucket_exists():
        print(f"Bucket deja existant : {BUCKET_NAME}")
    else:
        print(f"Creation du bucket : {BUCKET_NAME}")
        s3.create_bucket(Bucket=BUCKET_NAME)


def configure_public_access_block():
    s3.put_public_access_block(
        Bucket=BUCKET_NAME,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True
        }
    )


def configure_versioning():
    s3.put_bucket_versioning(
        Bucket=BUCKET_NAME,
        VersioningConfiguration={
            "Status": "Enabled"
        }
    )


def configure_encryption(kms_arn):
    s3.put_bucket_encryption(
        Bucket=BUCKET_NAME,
        ServerSideEncryptionConfiguration={
            "Rules": [
                {
                    "ApplyServerSideEncryptionByDefault": {
                        "SSEAlgorithm": "aws:kms",
                        "KMSMasterKeyID": kms_arn
                    },
                    "BucketKeyEnabled": True
                }
            ]
        }
    )


def configure_tags():
    s3.put_bucket_tagging(
        Bucket=BUCKET_NAME,
        Tagging={
            "TagSet": [
                {"Key": "Name", "Value": BUCKET_NAME},
                {"Key": "Project", "Value": "INF8102-TP4"},
                {"Key": "Matricules", "Value": "1562949-2560285"}
            ]
        }
    )


def verify_configuration(kms_arn):
    versioning = s3.get_bucket_versioning(
        Bucket=BUCKET_NAME
    )

    public_access = s3.get_public_access_block(
        Bucket=BUCKET_NAME
    )

    encryption = s3.get_bucket_encryption(
        Bucket=BUCKET_NAME
    )

    print()
    print("=== Verification S3 ===")
    print(f"Bucket : {BUCKET_NAME}")
    print(f"Region : {REGION}")
    print(f"Versioning : {versioning.get('Status')}")

    config = public_access["PublicAccessBlockConfiguration"]
    print(
        "Block Public Access :",
        config
    )

    rule = encryption[
        "ServerSideEncryptionConfiguration"
    ]["Rules"][0]

    print(
        "Chiffrement :",
        rule[
            "ApplyServerSideEncryptionByDefault"
        ]["SSEAlgorithm"]
    )

    print(
        "KMS Key ARN :",
        kms_arn
    )

    print()
    print("Configuration S3 validee")


def main():
    kms_arn = get_kms_arn()

    print("INF8102 TP4 - Configuration S3 securisee")
    print("Matricules : 1562949-2560285")

    create_bucket()
    configure_public_access_block()
    configure_versioning()
    configure_encryption(kms_arn)
    configure_tags()
    verify_configuration(kms_arn)


if __name__ == "__main__":
    main()
