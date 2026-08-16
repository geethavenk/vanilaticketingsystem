## What & why

<!-- What changed, and what problem it solves. -->

## Rules checklist

See [docs/RULES.md](../docs/RULES.md). Tick what applies:

- [ ] No AI/LLM added to the ticket flow (`C1`)
- [ ] Status changes go through `services/tickets.transition()` (`C3`)
- [ ] New routes declare their role/ownership checks (`C5`)
- [ ] No secrets, connection strings or account IDs in the diff (`C7`)
- [ ] Tests added for transitions / authz / uploads if touched (`T1`)
- [ ] Bug fix includes a regression test that failed before the fix (`T6`)
- [ ] `make check` passes locally

## Infra / cost

- [ ] No infrastructure change
- [ ] Infra change — `terraform plan` attached, cost impact stated below

<!-- Anything that costs money or changes IAM needs explicit sign-off. -->
