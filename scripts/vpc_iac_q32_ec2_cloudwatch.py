# INF8102 - TP4
# Question 3.2 - EC2, LabRole et alarmes CloudWatch
# Matricules : 1562949-2560285

import json
import sys
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
STACK_NAME = "inf8102-tp4-vpc"

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = BASE_DIR / "templates"

SOURCE_TEMPLATE = TEMPLATE_DIR / "vpc_q31_flowlogs.json"
TEMPLATE_FILE = TEMPLATE_DIR / "vpc_q32_ec2_cloudwatch.json"

INSTANCE_TYPE = "t3.micro"
KEY_NAME = "INF8102-PreLab-EC2"
INSTANCE_PROFILE = "LabInstanceProfile"

cloudformation = boto3.client(
    "cloudformation",
    region_name=REGION
)


def load_template():
    with SOURCE_TEMPLATE.open(
        "r",
        encoding="utf-8"
    ) as file:
        template = json.load(file)

    return template


def add_ami_parameter(template):
    template.setdefault("Parameters", {})

    template["Parameters"]["LatestAmiId"] = {
        "Description": (
            "Derniere AMI Amazon Linux 2023 x86_64"
        ),
        "Type": (
            "AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>"
        ),
        "Default": (
            "/aws/service/ami-amazon-linux-latest/"
            "al2023-ami-kernel-default-x86_64"
        )
    }


def ec2_resource(subnet_ref, name):
    return {
        "Type": "AWS::EC2::Instance",
        "Properties": {
            "ImageId": {
                "Ref": "LatestAmiId"
            },
            "InstanceType": INSTANCE_TYPE,
            "SubnetId": {
                "Ref": subnet_ref
            },
            "SecurityGroupIds": [
                {
                    "Ref": "IngressSecurityGroup"
                }
            ],
            "KeyName": KEY_NAME,
            "IamInstanceProfile": INSTANCE_PROFILE,
            "MetadataOptions": {
                "HttpTokens": "required",
                "HttpEndpoint": "enabled"
            },
            "BlockDeviceMappings": [
                {
                    "DeviceName": "/dev/xvda",
                    "Ebs": {
                        "VolumeType": "gp3",
                        "Encrypted": True,
                        "DeleteOnTermination": True
                    }
                }
            ],
            "Tags": [
                {
                    "Key": "Name",
                    "Value": name
                },
                {
                    "Key": "Project",
                    "Value": "INF8102-TP4"
                },
                {
                    "Key": "Matricules",
                    "Value": "1562949-2560285"
                }
            ]
        }
    }


def alarm_resource(instance_ref, alarm_name):
    return {
        "Type": "AWS::CloudWatch::Alarm",
        "Properties": {
            "AlarmName": alarm_name,
            "AlarmDescription": (
                "Alarme si le trafic entrant depasse "
                "1000 paquets par seconde"
            ),
            "ComparisonOperator": "GreaterThanThreshold",
            "Threshold": 1000,
            "EvaluationPeriods": 1,
            "DatapointsToAlarm": 1,
            "TreatMissingData": "notBreaching",
            "Metrics": [
                {
                    "Id": "m1",
                    "ReturnData": False,
                    "MetricStat": {
                        "Metric": {
                            "Namespace": "AWS/EC2",
                            "MetricName": "NetworkPacketsIn",
                            "Dimensions": [
                                {
                                    "Name": "InstanceId",
                                    "Value": {
                                        "Ref": instance_ref
                                    }
                                }
                            ]
                        },
                        "Period": 300,
                        "Stat": "Sum"
                    }
                },
                {
                    "Id": "pps",
                    "Expression": "m1 / PERIOD(m1)",
                    "Label": "NetworkPacketsIn packets/sec",
                    "ReturnData": True
                }
            ]
        }
    }


def build_template():
    template = load_template()

    template["Description"] = (
        "INF8102 TP4 - VPC avec Flow Logs, "
        "4 EC2 et alarmes CloudWatch"
    )

    add_ami_parameter(template)

    resources = template["Resources"]

    instances = {
        "PublicEC2AZ1": (
            "PublicSubnet1",
            "polystudent-ec2-public-az1"
        ),
        "PublicEC2AZ2": (
            "PublicSubnet2",
            "polystudent-ec2-public-az2"
        ),
        "PrivateEC2AZ1": (
            "PrivateSubnet1",
            "polystudent-ec2-private-az1"
        ),
        "PrivateEC2AZ2": (
            "PrivateSubnet2",
            "polystudent-ec2-private-az2"
        )
    }

    for logical_id, (subnet, name) in instances.items():
        resources[logical_id] = ec2_resource(
            subnet,
            name
        )

    alarms = {
        "PublicEC2AZ1Alarm": (
            "PublicEC2AZ1",
            "polystudent-public-az1-ingress-packets-gt-1000pps"
        ),
        "PublicEC2AZ2Alarm": (
            "PublicEC2AZ2",
            "polystudent-public-az2-ingress-packets-gt-1000pps"
        ),
        "PrivateEC2AZ1Alarm": (
            "PrivateEC2AZ1",
            "polystudent-private-az1-ingress-packets-gt-1000pps"
        ),
        "PrivateEC2AZ2Alarm": (
            "PrivateEC2AZ2",
            "polystudent-private-az2-ingress-packets-gt-1000pps"
        )
    }

    for logical_id, (instance, name) in alarms.items():
        resources[logical_id] = alarm_resource(
            instance,
            name
        )

    template.setdefault("Outputs", {})

    for logical_id in instances:
        template["Outputs"][f"{logical_id}Id"] = {
            "Value": {
                "Ref": logical_id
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
    print(" - 4 instances EC2")
    print(" - LabInstanceProfile / LabRole")
    print(" - 4 alarmes CloudWatch")
    print(" - seuil : 1000 paquets/seconde")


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


def main():
    print(
        "INF8102 TP4 - Question 3.2"
    )
    print(
        "EC2 + LabRole + CloudWatch"
    )
    print(
        "Matricules : 1562949-2560285"
    )

    template = build_template()
    save_template(template)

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
