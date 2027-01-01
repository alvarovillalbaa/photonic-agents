# Contributing to Report review

Start with the [setup guide](docs/launch/README.md#get-started), then look for an existing issue before opening a topic branch. Keep each change focused on one observable outcome. Include the steps to reproduce it with synthetic data.

## Reviewing Report review examples

Limit contributions to this independent educational guide. Use fictional examples. Verify that unknown outcomes stay distinct from measured zeros and that exports include no identifying data.

1. Reproduce the smallest case. Record the platform and runtime version, the expected result and the observed result. Use synthetic data and leave out secrets and identifying information.
2. For a change under `docs`, add a focused regression check or reproducible example. Keep the existing behavior for unrelated cases.
3. For an edit to the [portable exercise](docs/launch/index.html), disconnect from the network and try all five examples. Change **Review mode** with the keyboard. Check the saved JSON against the selected values, then reset. Update the [recipes](docs/launch/use-cases.md), image and captioned film if the interaction changes.
4. Open a pull request with the rationale, a before/after example, the checks you ran and anything still untested. Keep generated data, local configuration and unrelated changes out of the diff. Respect the [project license](LICENSE) and separate third-party terms.
