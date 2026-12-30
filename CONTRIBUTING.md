# Contributing to hatcher-ci

Search the issue list and existing PRs before starting. Include the runner phase, expected commit status and minimal test command. For a substantial behavior change, discuss the tradeoffs in an issue first.

Use Linux, Python 3.11+, Docker and a terminal. Run the offline suite from the repository root.

~~~sh
python3 -B -m unittest discover -s tests
~~~

Add a regression test with synthetic fixtures. Keep tests independent of real credentials, production hosts and remote APIs. Include the result, any skipped checks and documentation for changed configuration. Maintainers review changes under the [MIT license](LICENSE). Please follow our [code of conduct](CODE_OF_CONDUCT.md) and [private reporting guidance](SECURITY.md).
