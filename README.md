# Hatcher CI

Run offline tests for public GitHub repositories on your own Linux machine. A systemd timer checks branch heads every five minutes. Each changed revision gets a fresh Docker container. Optionally publish **Hatcher CI / Linux** on the exact GitHub commit.

```text
GitHub branch  →  poll and fetch  →  offline test container  →  local result
                                                              ↓ optional
                                                       GitHub commit status
```

No GitHub Actions runner, inbound webhook, database or GitHub credential is needed for local results. This project targets trusted main branches and small offline test suites. It does not deploy software or execute pull requests from forks.

## Try it

Use a dedicated Linux worker with systemd 252+, cgroup v2, rootful Docker Engine on the default socket, Bash, Git and Python 3.10+. Review the installer and scripts before running them with elevated privileges. The installer pulls the pinned Node 24 Debian image, checks its isolation and enables the timer. It refuses to overwrite an existing installation.

```sh
git clone https://github.com/HatcherLabs/hatcher-ci.git
cd hatcher-ci
sudo bash install.sh HatcherLabs agent-skills hatcher-relay
sudo hatcher-ci run
sudo hatcher-ci status
```

For your own repositories replace HatcherLabs with the GitHub owner and supply the repository names. Each installation monitors one owner. Use only the owner argument to start with an empty list. Add another project at any time.

```sh
sudo hatcher-ci add my-tool --branch main --test 'node --test && npm run demo'
sudo hatcher-ci logs my-tool
sudo hatcher-ci run my-tool --force
sudo hatcher-ci probe
systemctl list-timers hatcher-ci.timer
```

The default command is `npm test`. Git, Node.js 24, npm and Python 3 are available inside the image. No package installation runs before your command. Choose tests with everything they need already present. To test Hatcher CI itself on an installation for HatcherLabs use `sudo hatcher-ci add hatcher-ci --test 'python3 -B -m unittest discover -s tests'`.

## Optional commit statuses

The publisher requires GitHub CLI at /usr/bin/gh. Create a fine-grained GitHub token limited to the intended repositories with **Commit statuses** read and write access. Keep it on the worker. Put the token alone in a root-owned file, outside the checkout. Use an editor so the token stays out of shell history.

```sh
sudo install -m 600 /dev/null /etc/hatcher-ci/github-token
sudoedit /etc/hatcher-ci/github-token
sudo systemctl enable --now hatcher-ci-status.path hatcher-ci-status.timer
sudo systemctl start hatcher-ci-status.service
sudo journalctl -u hatcher-ci-status.service -n 20
```

The first command creates an empty file for initial setup. For rotation edit the existing file. The publisher runs as a separate dynamic systemd user, reads the credential with LoadCredential and calls GitHub through gh. Test containers receive no token. Only the status, context and a fixed description are sent on the tested SHA. The publisher reconciles pending, success, failure and error results with GitHub and retries unconfirmed updates. Existing checks may still affect the combined result.

## Operations and boundaries

- A networked container fetches a shallow Git repository. The test container checks out the pinned SHA without networking, host mounts or a Docker socket. It runs under UID 65534 with a read-only root filesystem, a 256 MiB temporary directory, 768 MiB RAM, one CPU and 96 tasks. The test timeout is five minutes. The Git archive must be under 96 MiB. Containers share the worker kernel. Keep this worker separate from sensitive workloads.
- Branch polling can skip intermediate commits. Successful revisions are cached by repository, commit, configuration, test script and image. A failed command is retried at the next poll. The latest 64 KiB of output per project stays under /var/lib/hatcher-ci. Outbox and confirmation files accumulate by commit. Monitor disk use and retain unconfirmed results.
- Edit /etc/hatcher-ci/projects/PROJECT.json to change a command or branch. Rename a file to end in .disabled to pause one project. To stop scheduling use `sudo systemctl disable --now hatcher-ci.timer hatcher-ci-status.path hatcher-ci-status.timer`. Let any running check finish. This preserves project files and history.
- Use `python3 -B -m unittest discover -s tests` for offline tests from the checkout. These tests simulate GitHub and Docker. Use `sudo hatcher-ci probe` and a run on a trusted public repository to test the actual worker. Review and update the pinned image as part of worker maintenance.

[MIT license](LICENSE) · [GitHub commit statuses](https://docs.github.com/en/rest/commits/statuses)
