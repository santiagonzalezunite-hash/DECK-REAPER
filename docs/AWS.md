# AWS deployment status

## Current status

- Target account: `926116019457`, region `us-east-1`.
- The existing `deck-reaper` profile was identified by STS as the account root user. `aws configure list` showed manually configured access and secret keys, without a session token. No AWS write operation was performed with this profile.
- No ECR repository, ECS service, or RDS database was found in the prior read-only inspection. App Runner is not enabled for this account.
- No image was built or pushed. Docker/build tooling is absent locally and passwordless `sudo` is unavailable.
- Cost Explorer returned `DataUnavailableException`; account credits and current usage could not be verified.
- The templates in `infrastructure/aws/deployment/` and the scoped `iam:PassRole` policy are preparation only. No CloudFormation change set or stack exists.

Do not use the root profile for deployment. Supply a non-root, short-lived role/Identity Center profile with the required permissions and verify it with `aws sts get-caller-identity`. If a temporary root bootstrap is unavoidable, use console/MFA-backed temporary credentials only to establish the non-root deployment role; do not use or create permanent root access keys.

## Prepared architecture

1. `ecr.yaml` creates an encrypted, immutable private ECR repository with scan-on-push. It is a separate stack so the image can be pushed before the application stack is created.
2. `ecs-express.yaml` defines an ECS Express service on Fargate, an HTTPS-managed Express ingress, PostgreSQL on private RDS, generated Secrets Manager values, and scoped execution/task/infrastructure roles.
3. RDS is encrypted, single-AZ, fixed at 20 GiB, and not publicly accessible. Its security group accepts PostgreSQL only from the application security group. The application container port 8000 is allowed only from the VPC CIDR; ports 8765 and 8766 are not opened.
4. The health endpoint `/healthz/` checks the database and returns only `ok` or `unavailable`. It is exempt from HTTP-to-HTTPS redirection solely so an internal load-balancer health probe can reach it; application traffic still requires HTTPS.
5. The ECS task uses `POSTGRES_SSLMODE=require`. This encrypts PostgreSQL transport; server-certificate hostname verification is not configured in the image yet.
6. The first stack creation defaults Django host/CSRF settings to localhost, intentionally preventing a successful public login until the generated service hostname is known. Update both parameters to the exact HTTPS hostname/origin after creation, then review and execute a second change set.
7. The service is deliberately capped at one task and RDS is single-AZ to bound initial costs; this is not a highly available production topology.

The ECS task uses only the official `AmazonECSTaskExecutionRolePolicy` and the official `AmazonECSInfrastructureRoleforExpressGatewayServices` policy, plus `secretsmanager:GetSecretValue` scoped to the two application secrets. The task role has no AWS permissions. `infrastructure/aws/iam/ecs-express-passrole.json` limits role passing to the named DECK roles and ECS services; it is only the `iam:PassRole` fragment, not a complete deployment permission set.

The application currently exposes anonymous account registration at `/api/auth/register/`. Before making the service public for single-owner use, restrict or disable public registration; otherwise anyone on the Internet can create an isolated account and enroll their own device.

## Agent connectivity limitation

After the backend is deployed, the agent can be configured with `DECK_BACKEND_URL=https://<service-host>` for outbound authenticated HTTPS heartbeat and operation polling. This has not been tested against AWS and does not mean the agent is connected.

The current MJPEG proxy opens a loopback connection to the Ubuntu agent. It cannot deliver video when Django is hosted on another machine. Cloud video needs a separately designed authenticated outbound transport (for example WebSocket/WebRTC with an appropriate relay); until then, remote video is not part of the AWS deployment. Do not expose agent ports 8765 or 8766.

## Cost estimate before any AWS creation

Indicative `us-east-1`, 730 hours/month, one always-running 0.25-vCPU/0.5-GiB x86 Fargate task, one `db.t4g.micro` Single-AZ PostgreSQL instance with 20 GiB gp3, two Secrets Manager secrets, one Express-managed Application Load Balancer, and two public IPv4 addresses:

| Component | Approximate monthly amount |
|---|---:|
| Fargate task | $9.01 |
| Application Load Balancer base hours | $16.43 |
| Two public IPv4 addresses | $7.30 |
| RDS `db.t4g.micro` compute | $11.68 |
| RDS 20 GiB gp3 storage | $2.30 |
| Two Secrets Manager secrets | $0.80 |
| **Indicative subtotal** | **about $47.52/month** |

This is a planning estimate, not a quote: budget roughly **$48-$60/month** after low-volume ALB capacity, logs, image storage, and a possible task public IPv4 address. It excludes data transfer, taxes, and burst CPU-credit overages. If a NAT Gateway is required, add about $32.85/month at $0.045/hour, plus data processing and transfer. Cost Explorer did not provide account data, so existing credits/free-tier eligibility remain unknown. Recheck the [AWS Pricing Calculator](https://calculator.aws/) and the change set immediately before creating anything that can incur charges.

Price references: [Fargate](https://aws.amazon.com/fargate/pricing/), [RDS for PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/), [Elastic Load Balancing](https://aws.amazon.com/elasticloadbalancing/pricing/), [VPC public IPv4 and NAT](https://aws.amazon.com/vpc/pricing/), [Secrets Manager](https://aws.amazon.com/secrets-manager/pricing/), and [ECR](https://aws.amazon.com/ecr/pricing/).

## Deployment sequence (not executed)

1. Configure and verify a non-root temporary deployment role. Do not proceed if STS reports root.
2. Validate `ecr.yaml`, create and review its change set, then execute it. Build the image, push an immutable tag/digest, and record its full ECR URI.
3. Confirm the selected VPC, VPC CIDR, and two subnets in distinct Availability Zones. Review recurring cost and the application security-group rule.
4. Validate `ecs-express.yaml`, create and inspect its change set, and obtain explicit cost authorization before executing it.
5. Read the HTTPS endpoint output. Update `DjangoAllowedHosts` and `DjangoCsrfTrustedOrigins` to that exact hostname/origin through a second reviewed change set.
6. Create the first dashboard account using the existing registration flow, then test login, health, PostgreSQL persistence, and authenticated API behavior.
7. Point the Ubuntu agent's `DECK_BACKEND_URL` to the HTTPS endpoint and enroll it with its existing authenticated registration flow. Verify heartbeat/polling independently. Do not claim AWS video support until its transport is implemented and tested.

No deployment, image publication, role creation, permission change, or AWS resource creation has been performed. The exact blockers are the root/static-credential profile and missing local image builder; a non-root deployment identity and an approved image-build environment are required before the sequence can proceed safely.
