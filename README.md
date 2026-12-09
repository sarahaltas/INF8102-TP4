# INF8102 – TP4 : Infrastructure as Code (IaC) Security

Polytechnique Montréal – Automne 2026

Membres : Claudia De Rojas Lanfranco, Sarah Al Taleb

## Structure

```
scripts/     Scripts Python (boto3, troposphere)
templates/   Gabarits CloudFormation (JSON) générés par les scripts
scans/       Rapport Trivy et extraction jq
report/      Rapport final (PDF)
```

Les captures d'écran du déploiement et de l'analyse sont intégrées au rapport final.

## Prérequis

Exécuté dans AWS CloudShell (us-east-1), dans un environnement AWS Learner Lab.

```bash
pip3 install boto3 troposphere
```

## Exécution

| Exercice | Commande |
|---|---|
| 1 – VPC | `python3 scripts/vpc_iac_q1_final.py deploy` |
| 2 – Bucket S3 | `python3 scripts/q2_s3.py` |
| 3.1 – VPC Flow Logs | `python3 scripts/vpc_iac_q31_flowlogs.py deploy` |
| 3.2 – EC2 et CloudWatch | `python3 scripts/vpc_iac_q32_ec2_cloudwatch.py deploy` |
| 3.3.1 – Réplication | `python3 scripts/q3_3_1_replication.py` |
| 3.3.2 – CloudTrail | `python3 scripts/q3_3_2_cloudtrail.py` |
