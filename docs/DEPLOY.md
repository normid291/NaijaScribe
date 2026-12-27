# NaijaScribe — AWS deployment runbook

Public demo deployment in `eu-west-2` (London), account `390866253808`, managed with
Terraform, with a CloudFormation fallback snapshot in `infra/cloudformation/`.
Designed for the hackathon: one small EC2 instance, Docker Compose,
Caddy automatic HTTPS, persistent EBS for models/outputs, SSM Session Manager
(no SSH port), CloudWatch logs/metrics, and GitHub Actions OIDC deploys via
SSM Run Command. No NAT gateway, load balancer, or custom domain.

## Deployment status: shut down (27 Dec 2026)

The public demo has been torn down and the GitHub deploy workflow disabled
(`disabled_manually`). **Nothing is running on AWS and billing has stopped.**

- All three CloudFormation stacks (`naijascribe-prod-runtime`,
  `naijascribe-prod-core`, `naijascribe-prod-app`) are `DELETE_COMPLETE`.
- EC2 instance `i-0f8883284733225a5` was terminated; both EBS volumes, the
  Elastic IP `18.132.187.148`, the security group, IAM roles, `/naijascribe/prod`
  log group and CloudWatch alarms were deleted.
- SSM SecureString `/naijascribe/prod/app-env` was deleted.
- The shared GitHub OIDC provider was left in place (account-level, may be used
  by other projects); repo variables `AWS_ROLE_ARN`, `AWS_REGION`,
  `EC2_INSTANCE_ID` may still exist until removed.
- The hosted URL `https://18-132-187-148.sslip.io` is no longer live.

The sections below are the original runbook kept for anyone who wants to
redeploy. Terraform files remain the primary IaC; the live stack had been
created from the equivalent templates in `infra/cloudformation/` because the
Terraform AWS provider download was blocked on the deployment network.

## What gets created (all tagged `Project=naijascribe`, `ManagedBy=Terraform`, `Environment=prod`)

| Resource | Name | Notes |
|---|---|---|
| EC2 instance | `naijascribe-prod-instance` | `t3.medium` — see `variables.tf`; Ubuntu 24.04, no key pair, IMDSv2 required |
| Root volume | `naijascribe-prod-root` | 20 GB gp3, encrypted |
| Data volume | `naijascribe-prod-data` | 15 GB gp3, encrypted, mounted `/opt/naijascribe/data` (`models/`, `out/`) |
| Elastic IP | `naijascribe-prod-eip` | associated with instance |
| Security group | `naijascribe-prod-web-sg` | inbound TCP 80/443 from `0.0.0.0/0` only; no port 22 |
| Instance role/profile | `naijascribe-prod-ec2-role` / `naijascribe-prod-ec2-profile` | `AmazonSSMManagedInstanceCore` + read `/naijascribe/prod/app-env` + KMS decrypt + CloudWatch Logs + namespace-scoped `PutMetricData` |
| GitHub OIDC role | `naijascribe-prod-github-deploy-role` | trust limited to `repo:normid291/NaijaScribe:ref:refs/heads/main`; `ssm:SendCommand` only to this instance + `AWS-RunShellScript`, plus read invocation status |
| Log group | `/naijascribe/prod` | Docker `awslogs` streams `app` + `caddy`; **14-day retention** |
| Alarms | `naijascribe-prod-memory-high`, `naijascribe-prod-disk-high`, `naijascribe-prod-status-check-failed` | CloudWatch console; no SNS email configured |

Secrets are **not** created by Terraform and never enter git, the Docker image, or
Terraform state. The operator creates SSM SecureString `/naijascribe/prod/app-env`
(AWS Console → Systems Manager → Parameter Store) with the three lines from the
local `.env` (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`). The instance syncs it to
`/opt/naijascribe/app.env` (mode 600, root only) at boot and before each deploy.

## Sizing, cost and memory diagnosis

Approved for the demo: **`t3.medium` (2 vCPU, 4 GB RAM)** with 2 GB swap and
`NAIJASCRIBE_MAX_ACTIVE_VIDEO_JOBS=1`. Estimated on-demand monthly cost in
`eu-west-2` (730 h): EC2 $34.46 + 35 GB gp3 $3.25 + public IPv4/EIP $3.65 +
CloudWatch logs/metrics ~$1–3 + data transfer $0 (first 100 GB/month free) ≈
**$43–45/month**. `t3.large` (8 GB, ~$78–87/month) is the recommended upgrade if
more concurrent video traffic is expected.

Local memory probe (one sample clip): ~35 MB after imports, ~266 MB RSS with
Tok234 Mini loaded, ~1,335 MB peak / ~1,373 MB RSS after Tok234 Large is also
loaded, stable across repeats. Both recognizers are cached per process; the
subtitled-video path always uses Large. The previously observed ~2.7 GB after a
day is consistent with both models resident plus long-video decode/render peak
and retained allocator arenas rather than a confirmed leak. On the server:

- one gunicorn worker (`--workers 1 --threads 4`) → models loaded once;
- `MALLOC_ARENA_MAX=2` limits glibc arena growth;
- only one active video job at a time;
- `scripts/instance/naijascribe-mem.sh` runs every minute via systemd timer,
  appends to `/var/log/naijascribe-memory.log`, and publishes `MemoryUsedPercent`,
  `DataDiskUsedPercent`, `AppRssMB` to CloudWatch (`NaijaScribe/Prod`);
- check trends with:
  ```bash
  aws cloudwatch get-metric-statistics --region eu-west-2 \
    --namespace NaijaScribe/Prod --metric-name AppRssMB \
    --dimensions Name=InstanceId,Value=<instance-id> \
    --start-time "$(date -u -d '1 hour ago' +%FT%TZ)" \
    --end-time "$(date -u +%FT%TZ)" --period 60 --statistics Average
  ```
  or via SSM: `aws ssm start-session --target <instance-id> --region eu-west-2`,
  then `tail -n 60 /var/log/naijascribe-memory.log`.

## Limits and public-demo protections

- Uploads: `/api/process` accepts audio/video extensions only; subtitled video
  accepts MP4/MOV/MKV/WebM/M4V/AVI only; Flask `MAX_CONTENT_LENGTH` = 205 MB
  (200 MB video limit) and 5-minute duration limit; Caddy rejects bodies >210 MB.
- Per-IP rate limits (in-memory, single worker; real client IP via Caddy +
  `ProxyFix`): `/api/process` 30/min + 120/h; `/api/sample` 30/min + 120/h;
  POST `/api/video/jobs` 10/min + 40/h; POST render 20/min + 60/h.
- One active background video job (`NAIJASCRIBE_MAX_ACTIVE_VIDEO_JOBS`); extra
  requests get HTTP 429 with a retry message.
- Set an LLM provider spending cap before opening the link publicly.
- To pause automatic deploys while judges are using the demo:
  ```bash
  gh workflow disable deploy.yml -R normid291/NaijaScribe
  # re-enable afterwards:
  gh workflow enable deploy.yml -R normid291/NaijaScribe
  ```
  Disabling the workflow does not affect the running instance.

## Deploy

Requires Terraform ≥ 1.6 and AWS credentials for account `390866253808`.

```bash
cd infra/terraform
terraform init
terraform plan -out=naijascribe.tfplan
terraform apply naijascribe.tfplan
```

Outputs include `instance_id`, `public_ip`, `ec2_hostname`, `sslip_hostname`,
`github_deploy_role_arn`, `ssm_shell_command`. The instance bootstraps itself:
installs Docker/Compose v2/ffmpeg/AWS CLI v2/SSM agent, enables 2 GB swap, formats
and mounts the data volume (only if unformatted), clones `main` into
`/opt/naijascribe/app`, installs helper scripts, syncs the SSM env file, selects
the public hostname (`ec2-<ip-dashes>.eu-west-2.compute.amazonaws.com`, falling
back to `<ip-dashes>.sslip.io`), then runs `docker compose up -d --build`.
Models are downloaded on first container start into EBS via
`scripts/fetch_models.sh` and are not baked into the image.

Then set GitHub repository variables (no secrets):

```bash
gh variable set AWS_ROLE_ARN -R normid291/NaijaScribe --body "<terraform output github_deploy_role_arn>"
gh variable set AWS_REGION -R normid291/NaijaScribe --body "eu-west-2"
gh variable set EC2_INSTANCE_ID -R normid291/NaijaScribe --body "<terraform output instance_id>"
```

The operator creates or updates the SecureString parameter
`/naijascribe/prod/app-env` (`eu-west-2`) with the `.env` contents, then re-runs
the deploy workflow (or pushes a commit) so the instance refreshes
`/opt/naijascribe/app.env`. Currently set to version 1; to rotate the key,
update the parameter and re-run the deploy workflow.

## Updates / rollback

`.github/workflows/deploy.yml` runs on push to `main` (and manual dispatch),
with `permissions: id-token: write, contents: read`, OIDC-only AWS auth, and
`concurrency: naijascribe-prod-deploy` (`cancel-in-progress: false`). It sends
one SSM `AWS-RunShellScript` command to the instance:

1. `git fetch origin main && git reset --hard origin/main`;
2. refresh `/opt/naijascribe/app.env` from SSM and helper scripts;
3. `docker compose up -d --build`;
4. health check `curl -fsS http://localhost:5000/` (and `/api/video/health`);
5. on build or health failure: `git reset --hard <previous commit>`, rebuild,
   restart previous version, verify it healthy, exit non-zero so the workflow
   run fails.

The workflow fails unless the SSM invocation finishes with status `Success`.

Safety: models and `out/` live on EBS and Caddy certificates live in named
volumes, so redeploys preserve them. Redeploy has a short restart gap; in-memory
video-job state is lost if the container restarts mid-job (finished files on
EBS remain). In-flight uploads/jobs are interrupted during the restart.

Manual deploy/restart on the instance via SSM Session Manager:

```bash
aws ssm start-session --target <instance-id> --region eu-west-2
# on the instance:
cd /opt/naijascribe/app
docker compose --env-file /opt/naijascribe/deploy.env ps
docker compose --env-file /opt/naijascribe/deploy.env logs -f app caddy
```

## Teardown

> Completed on 27 Dec 2026: all stacks, resources and the SSM parameter below
> were deleted and verified. The instructions are kept for future deployments.

Download any outputs you want from `/opt/naijascribe/data/out` first — the EBS
volume is deleted on destroy.

For a CloudFormation deployment (no Terraform state exists):

```bash
aws cloudformation delete-stack --stack-name naijascribe-prod-runtime --region eu-west-2
aws cloudformation wait stack-delete-complete --stack-name naijascribe-prod-runtime --region eu-west-2
aws cloudformation delete-stack --stack-name naijascribe-prod-core --region eu-west-2
aws cloudformation wait stack-delete-complete --stack-name naijascribe-prod-core --region eu-west-2
# empty failed rollback stack from the first attempt:
aws cloudformation delete-stack --stack-name naijascribe-prod-app --region eu-west-2
```

For a Terraform-created deployment:

```bash
cd infra/terraform
terraform destroy
```

This removes EC2, both EBS volumes, EIP, security group, IAM roles/profile, log
group and alarms. Then:

1. Delete SSM parameter `/naijascribe/prod/app-env` in the AWS Console
   (also destroys the encrypted secret); optionally remove the CloudWatch
   metrics retention (they expire automatically).
2. Remove GitHub variables if desired:
   ```bash
   for v in AWS_ROLE_ARN AWS_REGION EC2_INSTANCE_ID; do
     gh variable delete "$v" -R normid291/NaijaScribe --yes
   done
   ```
3. Keep or delete the local Terraform state only after destroy; never commit it.
