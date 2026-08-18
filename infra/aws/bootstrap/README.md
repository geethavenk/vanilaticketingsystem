# AWS bootstrap

Applied **once, by hand, with your admin session**. Everything here is free to
leave standing, which is the point: tear the environment down whenever you
like and rebuild with one command instead of starting over.

| | |
|---|---|
| Terraform state bucket | versioned, encrypted, private |
| GitHub OIDC provider | so Actions gets short-lived tokens, never a stored key |
| Deploy role | what CI assumes — see below |
| App Runner roles | the identities the running container uses |
| Budget alarm | the "did I forget to destroy it?" tripwire |

## Apply

```bash
cp terraform.tfvars.example terraform.tfvars   # fill in alert_email
terraform init
AWS_PROFILE=personal terraform plan -out=tfplan
AWS_PROFILE=personal terraform apply tfplan
```

Always `plan -out` then `apply <plan>`, never a bare `apply`: it guarantees
what you reviewed is what runs.

## Why the deploy role is shaped this way

**It cannot touch IAM.** Every role the environment needs is created here, by
you. So the deploy role never needs `iam:CreateRole`, and privilege
escalation is absent by construction rather than fenced off with a
permissions boundary.

**It is gated on the GitHub Environment, not the repository.** The trust
condition is:

```
repo:<owner>/<repo>:environment:dev
```

This repository is public, so anyone can open a pull request containing
workflow changes. Trusting the repo generally — or `pull_request` — would
hand AWS access to submitted code. Requiring the environment means only a run
GitHub has admitted to `dev` gets a token, and you can make that require your
approval.

**Everything is locked to one region**, and billing, Organizations and the
budget itself are explicitly denied. It cannot quietly widen its own limits.

Terraform genuinely needs broad create/delete across EC2/RDS/S3/Secrets/App
Runner — there is no honest way to make that narrow. Bounding the blast radius
is worth more than a long allow-list that still amounts to the same power.

## State

Bootstrap keeps **local state**, because it is what creates the state bucket —
it cannot store its state there on the first run. `terraform.tfstate` is
gitignored.

To move it into S3 afterwards, add to `versions.tf`:

```hcl
backend "s3" {
  bucket       = "ticketing-dev-tfstate-<account-id>"
  key          = "bootstrap/terraform.tfstate"
  region       = "eu-central-1"
  use_lockfile = true
}
```

then `terraform init -migrate-state`. Optional — for a single-operator project
the local file is fine as long as you do not lose it. If you do, the resources
still exist; you would `terraform import` them or recreate under new names.

## Removing it

The state bucket has `prevent_destroy = true`, so `terraform destroy` will
refuse. That is deliberate — losing state is worse than a stuck destroy. To
really remove everything: delete that `lifecycle` block, empty the bucket, then
destroy.

Only do that if you are finished with the project entirely. Destroying
bootstrap does not save money; it just means rebuilding from scratch later.
