# RCCG Livestream Readiness Dashboard

[![Tests](https://github.com/SAMADEBIYI/rccg-livestream-readiness-dashboard/actions/workflows/tests.yml/badge.svg)](https://github.com/SAMADEBIYI/rccg-livestream-readiness-dashboard/actions/workflows/tests.yml)

A pre-service checklist for a church media team. It tests whether the livestream equipment is reachable on the network, walks a volunteer through the production checks, and produces a CSV report. Built with Streamlit.

![Running the network checks, fixing a failed device, and completing the checklist](docs/demo.gif)

## The problem

Before a livestream, someone has to confirm that the camera and streaming PC are online and that audio, video inputs and lyrics all work. Done from memory, steps can get skipped, and when something fails it is not always clear what to try next or who already checked what. This dashboard turns that routine into the same five checks every time, with troubleshooting steps beside each one and a report to hand over.

## What it does

- The network checks open a TCP connection to the PTZ camera and the streaming PC at the same time and show Pass or Fail with the reason (for example "Connection refused"). If you change an address or port after a run, the old results are marked out of date so they cannot be mistaken for current ones.
- The production checklist covers Behringer X32 audio, vMix inputs and EasyWorship lyrics. Each item says what to verify and what to try if it fails.
- The overall verdict is Ready only when all five checks pass, and Needs attention as soon as one fails. A summary row and progress bar at the top show how many have passed.
- The CSV report has one row per check with the service name, volunteer, result, detail and notes. Cell values that spreadsheet programs would treat as formulas are prefixed with `'`, so opening the report in Excel cannot run anything.

## Screenshots

All five checks passed:

![Dashboard with every check passing](docs/screenshots/ready.png)

One device unreachable:

![Dashboard flagging a failed network check](docs/screenshots/needs-attention.png)

## How it is built

- The interface is Streamlit. Check results are kept in the session, so they survive Streamlit's reruns.
- Each device check is `socket.create_connection` with a 2-second timeout, run in a thread pool so a slow device does not hold up the other one.
- The logic lives in plain functions (`check_device`, `make_report`) outside the page code, so tests can call them directly.
- The page tests use `AppTest`, Streamlit's test harness, to fill in addresses, press the button, tick the checklist and check the verdict.

## Why there is no hosted demo

The network checks only make sense on the media team's own network, where the camera and streaming PC live. On a public server the same feature would let any visitor probe hosts and ports from that server, so the app is meant to run on the media PC and listens on `127.0.0.1` only.

## Tests

5 pytest tests cover passing, failing and unconfigured device checks, formula neutralising in the CSV, the initial state, the Ready verdict and the Needs attention verdict. GitHub Actions runs them on Python 3.11, 3.12 and 3.13 on every push.

## Run locally

Use Python 3.11 or newer. Run these commands from the project root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, use `py -m venv .venv` and `.venv\Scripts\Activate.ps1`.

```sh
python -m streamlit run app.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501. Run it on a computer that can reach the production network, then:

1. Enter the service and volunteer details, the PTZ camera and streaming PC addresses, and a TCP port each device is known to listen on. The starting ports (80 and 445) are only examples.
2. Run the network checks. A failure can mean a wrong address, a closed port, a firewall rule or a network fault. Expand Troubleshooting for what to try.
3. Mark the three production checks Pass or Fail, add notes, and download the CSV.

Results live in the browser session, so download the report before refreshing or closing the tab.

To try it without any equipment, point a device at `127.0.0.1` port `8501`. That checks the dashboard against itself and passes.

To run the tests:

```sh
python -m pip install pytest
python -m pytest
```

## Limitations

The two devices and three checklist items are written into `app.py`, so another team would edit those lists to match its own setup. A TCP connection shows that a device is reachable on the network, not that it is sending a good picture or sound, which is why the production checks stay manual.

## License

MIT. See [LICENSE](LICENSE).
