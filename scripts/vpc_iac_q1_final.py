# INF8102 - TP4
# Exercice 1 - Etape 5
# Configuration du Security Group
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

SOURCE_TEMPLATE = TEMPLATE_DIR / "vpc_step4_routing.json"
TEMPLATE_FILE = TEMPLATE_DIR / "vpc_step5_security_group.json"

if not SOURCE_TEMPLATE.exists():
    raise FileNotFoundError(
        f"Le template precedent est introuvable : {SOURCE_TEMPLATE}"
    )

with SOURCE_TEMPLATE.open("r", encoding="utf-8") as f:
    template = json.load(f)

template["Description"] = (
    "INF8102 TP4 - Exercice 1 - Etape 5 - Security Group"
)

template["Resources"]["IngressSecurityGroup"] = {
    "Type": "AWS::EC2::SecurityGroup",
    "Properties": {
        "GroupName": "polystudent-tp4-sg",
        "GroupDescription": (
            "Security Group INF8102 TP4 - SSH, HTTP, HTTPS, "
            "DNS, bases de donnees et services"
        ),
        "VpcId": {
            "Ref": "VPC"
        },
        "SecurityGroupIngress": [

            {
                "IpProtocol": "tcp",
                "FromPort": 22,
                "ToPort": 22,
                "CidrIp": "0.0.0.0/0",
                "Description": "SSH"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 80,
                "ToPort": 80,
                "CidrIp": "0.0.0.0/0",
                "Description": "HTTP"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 443,
                "ToPort": 443,
                "CidrIp": "0.0.0.0/0",
                "Description": "HTTPS"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 53,
                "ToPort": 53,
                "CidrIp": "10.0.0.0/16",
                "Description": "DNS TCP"
            },

            {
                "IpProtocol": "udp",
                "FromPort": 53,
                "ToPort": 53,
                "CidrIp": "10.0.0.0/16",
                "Description": "DNS UDP"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 1433,
                "ToPort": 1433,
                "CidrIp": "10.0.0.0/16",
                "Description": "MSSQL"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 5432,
                "ToPort": 5432,
                "CidrIp": "10.0.0.0/16",
                "Description": "PostgreSQL"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 3306,
                "ToPort": 3306,
                "CidrIp": "10.0.0.0/16",
                "Description": "MySQL"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 3389,
                "ToPort": 3389,
                "CidrIp": "10.0.0.0/16",
                "Description": "RDP"
            },

            {
                "IpProtocol": "udp",
                "FromPort": 1514,
                "ToPort": 1514,
                "CidrIp": "10.0.0.0/16",
                "Description": "OSSEC"
            },

            {
                "IpProtocol": "tcp",
                "FromPort": 9200,
                "ToPort": 9300,
                "CidrIp": "10.0.0.0/16",
                "Description": "Elasticsearch"
            }
        ],
        "Tags": [
            {
                "Key": "Name",
                "Value": "polystudent-tp4-sg"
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

template["Outputs"]["SecurityGroupId"] = {
    "Description": "Identifiant du Security Group TP4",
    "Value": {
        "Ref": "IngressSecurityGroup"
    }
}


def save_template():
    with TEMPLATE_FILE.open("w", encoding="utf-8") as f:
        json.dump(template, f, indent=4)
        f.write("\n")

    rules = template["Resources"]["IngressSecurityGroup"][
        "Properties"
    ]["SecurityGroupIngress"]

    print("=== Template genere ===")
    print(f"Fichier : {TEMPLATE_FILE}")
    print("Security Group : polystudent-tp4-sg")
    print(f"Nombre de regles entrantes : {len(rules)}")
    print("Ports : 22, 80, 443, 53 TCP/UDP, 1433, 5432,")
    print("        3306, 3389, 1514 UDP, 9200-9300")


def deploy():
    cf = boto3.client(
        "cloudformation",
        region_name=REGION
    )

    body = TEMPLATE_FILE.read_text(
        encoding="utf-8"
    )

    try:
        cf.describe_stacks(
            StackName=STACK_NAME
        )
        exists = True

    except ClientError as exc:
        if "does not exist" in str(exc):
            exists = False
        else:
            raise

    if exists:
        print(
            f"Mise a jour de la pile : {STACK_NAME}"
        )

        try:
            cf.update_stack(
                StackName=STACK_NAME,
                TemplateBody=body
            )

            cf.get_waiter(
                "stack_update_complete"
            ).wait(
                StackName=STACK_NAME
            )

        except ClientError as exc:
            if "No updates are to be performed" in str(exc):
                print(
                    "Aucune modification a appliquer."
                )
            else:
                raise

    else:
        print(
            f"Creation de la pile : {STACK_NAME}"
        )

        cf.create_stack(
            StackName=STACK_NAME,
            TemplateBody=body
        )

        cf.get_waiter(
            "stack_create_complete"
        ).wait(
            StackName=STACK_NAME
        )

    stack = cf.describe_stacks(
        StackName=STACK_NAME
    )["Stacks"][0]

    print("=== Deploiement termine ===")
    print(f"Pile : {STACK_NAME}")
    print(
        f"Statut : {stack['StackStatus']}"
    )

    for output in stack.get(
        "Outputs", []
    ):
        print(
            f"{output['OutputKey']} : "
            f"{output['OutputValue']}"
        )


if __name__ == "__main__":

    print(
        "INF8102 TP4 - Exercice 1 - "
        "Etape 5 Security Group"
    )

    print(
        "Matricules : 1562949-2560285"
    )

    save_template()

    if (
        len(sys.argv) > 1
        and sys.argv[1] == "deploy"
    ):
        deploy()

    else:
        print(
            "Mode generation seulement."
        )
