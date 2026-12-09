# INF8102 - TP4
# Configuration des VPC Flow Logs vers Amazon S3
# Matricules : 1562949-2560285

import json
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
STACK_NAME = "inf8102-tp4-vpc"

BUCKET_NAME = "polystudents3-tp4-1562949-2560285"
KMS_KEY_ID = "131c0e36-0827-44fc-adc7-67d24caa9cfb"

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = BASE_DIR / "templates"

SOURCE_TEMPLATE = TEMPLATE_DIR / "vpc_final.json"
TEMPLATE_FILE = TEMPLATE_DIR / "vpc_q31_flowlogs.json"

cloudformation = boto3.client(
    "cloudformation",
    region_name=REGION
)

kms = boto3.client(
    "kms",
    region_name=REGION
)

sts = boto3.client(
    "sts",
    region_name=REGION
)


def get_account_id():
    return sts.get_caller_identity()["Account"]


def get_kms_arn():
    response = kms.describe_key(
        KeyId=KMS_KEY_ID
    )

    metadata = response["KeyMetadata"]

    if metadata["KeySpec"] != "SYMMETRIC_DEFAULT":
        raise RuntimeError(
            "La cle KMS selectionnee doit etre symetrique."
        )

    return metadata["Arn"]


def configure_kms_policy(account_id):
    response = kms.get_key_policy(
        KeyId=KMS_KEY_ID,
        PolicyName="default"
    )

    policy = json.loads(response["Policy"])

    sid = "AllowVPCFlowLogsDelivery"

    for statement in policy.get("Statement", []):
        if statement.get("Sid") == sid:
            print("Permission KMS Flow Logs deja presente.")
            return

    statement = {
        "Sid": sid,
        "Effect": "Allow",
        "Principal": {
            "Service": "delivery.logs.amazonaws.com"
        },
        "Action": [
            "kms:Encrypt",
            "kms:Decrypt",
            "kms:ReEncrypt*",
            "kms:GenerateDataKey*",
            "kms:DescribeKey"
        ],
        "Resource": "*",
        "Condition": {
            "StringEquals": {
                "aws:SourceAccount": account_id
            },
            "ArnLike": {
                "aws:SourceArn": (
                    f"arn:aws:logs:{REGION}:"
                    f"{account_id}:*"
                )
            }
        }
    }

    policy.setdefault("Statement", []).append(
        statement
    )

    kms.put_key_policy(
        KeyId=KMS_KEY_ID,
        PolicyName="default",
        Policy=json.dumps(policy)
    )

    print("Permission KMS Flow Logs ajoutee.")


def build_template(account_id):
    if not SOURCE_TEMPLATE.exists():
        raise FileNotFoundError(
            f"Template introuvable : {SOURCE_TEMPLATE}"
        )

    with SOURCE_TEMPLATE.open(
        "r",
        encoding="utf-8"
    ) as file:
        template = json.load(file)

    template["Description"] = (
        "INF8102 TP4 - VPC avec Flow Logs REJECT vers S3"
    )

    bucket_arn = (
        f"arn:aws:s3:::{BUCKET_NAME}"
    )

    template["Resources"]["FlowLogsBucketPolicy"] = {
        "Type": "AWS::S3::BucketPolicy",
        "Properties": {
            "Bucket": BUCKET_NAME,
            "PolicyDocument": {
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Sid": "AWSLogDeliveryAclCheck",
                        "Effect": "Allow",
                        "Principal": {
                            "Service": (
                                "delivery.logs.amazonaws.com"
                            )
                        },
                        "Action": [
                            "s3:GetBucketAcl",
                            "s3:ListBucket"
                        ],
                        "Resource": bucket_arn,
                        "Condition": {
                            "StringEquals": {
                                "aws:SourceAccount": (
                                    account_id
                                )
                            },
                            "ArnLike": {
                                "aws:SourceArn": (
                                    f"arn:aws:logs:"
                                    f"{REGION}:"
                                    f"{account_id}:*"
                                )
                            }
                        }
                    },
                    {
                        "Sid": "AWSLogDeliveryWrite",
                        "Effect": "Allow",
                        "Principal": {
                            "Service": (
                                "delivery.logs.amazonaws.com"
                            )
                        },
                        "Action": "s3:PutObject",
                        "Resource": (
                            f"{bucket_arn}/AWSLogs/"
                            f"{account_id}/*"
                        ),
                        "Condition": {
                            "StringEquals": {
                                "s3:x-amz-acl": (
                                    "bucket-owner-full-control"
                                ),
                                "aws:SourceAccount": (
                                    account_id
                                )
                            },
                            "ArnLike": {
                                "aws:SourceArn": (
                                    f"arn:aws:logs:"
                                    f"{REGION}:"
                                    f"{account_id}:*"
                                )
                            }
                        }
                    }
                ]
            }
        }
    }

    template["Resources"]["VPCFlowLog"] = {
        "Type": "AWS::EC2::FlowLog",
        "DependsOn": "FlowLogsBucketPolicy",
        "Properties": {
            "ResourceId": {
                "Ref": "VPC"
            },
            "ResourceType": "VPC",
            "TrafficType": "REJECT",
            "LogDestinationType": "s3",
            "LogDestination": bucket_arn,
            "MaxAggregationInterval": 60
        }
    }

    template["Outputs"]["VPCFlowLogId"] = {
        "Description": "Identifiant du VPC Flow Log",
        "Value": {
            "Ref": "VPCFlowLog"
        }
    }

    return template


def save_template(template):
    with TEMPLATE_FILE.open(
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            template,
            file,
            indent=4
        )
        file.write("\n")

    print()
    print("=== Template genere ===")
    print(f"Source : {SOURCE_TEMPLATE.name}")
    print(f"Nouvelle version : {TEMPLATE_FILE.name}")
    print("Ajouts :")
    print(" - FlowLogsBucketPolicy")
    print(" - VPCFlowLog")
    print("Trafic capture : REJECT")
    print(f"Destination : {BUCKET_NAME}")


def deploy():
    template_body = TEMPLATE_FILE.read_text(
        encoding="utf-8"
    )

    print()
    print(
        f"Mise a jour de la pile : {STACK_NAME}"
    )

    try:
        cloudformation.update_stack(
            StackName=STACK_NAME,
            TemplateBody=template_body
        )

        cloudformation.get_waiter(
            "stack_update_complete"
        ).wait(
            StackName=STACK_NAME
        )

    except ClientError as error:
        if "No updates are to be performed" in str(error):
            print(
                "Aucune modification a appliquer."
            )
        else:
            raise

    stack = cloudformation.describe_stacks(
        StackName=STACK_NAME
    )["Stacks"][0]

    print()
    print("=== Deploiement termine ===")
    print(f"Pile : {STACK_NAME}")
    print(f"Statut : {stack['StackStatus']}")

    for output in stack.get("Outputs", []):
        if output["OutputKey"] in [
            "VPCId",
            "VPCFlowLogId"
        ]:
            print(
                f"{output['OutputKey']} : "
                f"{output['OutputValue']}"
            )


def main():
    print(
        "INF8102 TP4 - Configuration des VPC Flow Logs"
    )
    print(
        "Matricules : 1562949-2560285"
    )

    account_id = get_account_id()
    kms_arn = get_kms_arn()

    print(f"Compte AWS : {account_id}")
    print(f"Cle KMS : {kms_arn}")

    configure_kms_policy(
        account_id
    )

    template = build_template(
        account_id
    )

    save_template(
        template
    )

    if (
        len(sys.argv) > 1
        and sys.argv[1] == "deploy"
    ):
        deploy()
    else:
        print(
            "Mode generation seulement."
        )


if __name__ == "__main__":
    main()
