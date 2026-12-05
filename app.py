import csv
import io
import socket
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import streamlit as st

DEVICES = (
    ("PTZ camera", "Check camera power or PoE, the switch link, and the camera IP and service port."),
    ("Streaming PC", "Wake the PC, check its Ethernet connection, and confirm the selected service is listening and allowed by the firewall."),
)
CHECKLIST = (
    ("Behringer X32 audio", "Listen on the stream bus and confirm clean audio from a mic and playback.",
     "Check input gain, channel mute, bus sends and the output patch. Verify the returned signal on the streaming PC."),
    ("vMix inputs", "Preview the camera and media inputs and confirm audio meters respond.",
     "Check the capture or network source, reselect the input and confirm the intended audio source is enabled."),
    ("EasyWorship lyrics", "Preview a lyric slide and confirm it appears correctly in the stream preview.",
     "Verify the service schedule and destination display or capture source. Test the lyrics again in vMix preview."),
)


def check_device(endpoint):
    host, port = endpoint
    if not host:
        return "Not configured", "Enter a hostname or IP address."
    try:
        with socket.create_connection((host, port), timeout=2):
            return "Pass", "TCP connection established."
    except OSError as error:
        return "Fail", error.strerror or str(error)


def make_report(generated, verdict, volunteer, service, observed, automatic, manual, notes):
    file = io.StringIO()
    writer = csv.writer(file)
    writer.writerow(("Report generated", "Readiness", "Volunteer", "Service", "Checked at",
                     "Type", "Check", "Target", "Result", "Detail", "Notes"))

    def safe(value):
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")) else value

    for kind, checked, rows in (("TCP", observed, automatic), ("Manual", "", manual)):
        for name, target, status, detail in rows:
            writer.writerow(map(safe, (generated, verdict, volunteer, service, checked,
                                       kind, name, target, status, detail, notes)))
    return file.getvalue()


DEVICE_ICONS = (":material/videocam:", ":material/computer:")
CHECKLIST_ICONS = (":material/graphic_eq:", ":material/live_tv:", ":material/lyrics:")
STATUS_STYLE = {
    "Pass": (st.success, ":material/check_circle:"),
    "Fail": (st.error, ":material/error:"),
}

STYLE = """
<style>
.hero {
  padding: 1.6rem 1.8rem; border-radius: 16px; margin-bottom: .6rem;
  background: radial-gradient(600px 220px at 0% 0%, rgba(59,130,246,.40), transparent 70%),
              linear-gradient(135deg, #12204a, #0f172a 60%);
  border: 1px solid #1e3a8a;
}
.hero .eyebrow { color: #bfdbfe; font-size: .78rem; font-weight: 700; letter-spacing: .14em; }
.hero h1 { margin: .2rem 0 .3rem; padding: 0; font-size: 2.3rem; letter-spacing: -.02em; }
.hero p { margin: 0; color: #c3cfe2; }
.step { display: inline-grid; place-items: center; width: 1.7rem; height: 1.7rem; margin-right: .55rem;
  border-radius: 8px; background: #2563eb; color: #fff; font-size: .95rem; font-weight: 700; vertical-align: .15rem; }
.section-title { font-size: 1.45rem; font-weight: 700; margin: 1.4rem 0 .1rem; }
[data-testid="stMetric"] { background: #111a2e; border: 1px solid #1e2a40; border-radius: 12px; padding: .8rem 1rem; }
[data-testid="stMetricValue"] { font-size: 1.55rem; font-weight: 600; }
</style>
"""


def section(number, title):
    st.markdown(f'<div class="section-title"><span class="step">{number}</span>{title}</div>',
                unsafe_allow_html=True)


def show_status(status, detail=None):
    show, icon = STATUS_STYLE.get(status, (st.info, ":material/schedule:"))
    show(status, icon=icon)
    if detail:
        st.caption(detail)


def main():
    st.set_page_config(page_title="RCCG Livestream Readiness", page_icon="🎥", layout="wide")
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown("""
<div class="hero">
  <div class="eyebrow">RCCG MEDIA TEAM</div>
  <h1>Livestream readiness</h1>
  <p>Run your network checks and walk through the production checklist before service.</p>
</div>
""", unsafe_allow_html=True)
    summary = st.container()

    sidebar = st.sidebar
    sidebar.header(":material/event: Service details")
    service = sidebar.text_input("Service or event", max_chars=100, placeholder="e.g. Sunday Service")
    volunteer = sidebar.text_input("Volunteer", max_chars=100, placeholder="Your name")
    sidebar.divider()
    sidebar.header(":material/lan: Device endpoints")
    sidebar.caption("Enter the address and a known listening TCP port for each device.")
    endpoints = []
    for index, (name, _) in enumerate(DEVICES):
        host = sidebar.text_input(f"{name} host", max_chars=253, placeholder="IP address or hostname").strip()
        port = sidebar.number_input(f"{name} TCP port", 1, 65535, 80 if index == 0 else 445)
        endpoints.append((host, port))

    section(1, "Network checks")
    st.caption("TCP checks run from the computer hosting this dashboard and measure reachability to the selected service port.")
    if st.button("Run network checks", type="primary", icon=":material/network_check:",
                 disabled=not any(host for host, _ in endpoints)):
        with st.spinner("Checking device endpoints…"):
            with ThreadPoolExecutor(max_workers=len(DEVICES)) as pool:
                results = list(pool.map(check_device, endpoints))
        st.session_state.network = (endpoints, results, datetime.now().astimezone().isoformat(timespec="seconds"))
    saved_endpoints, results, observed = st.session_state.get("network", ([], [], ""))
    automatic = []
    all_current = saved_endpoints == endpoints
    if all_current:
        st.caption(f":material/history: Last run {observed}")
    elif not any(host for host, _ in endpoints):
        st.caption(":material/arrow_back: Add a device address in the sidebar to enable the checks.")
    for index, (column, (name, help_text)) in enumerate(zip(st.columns(2), DEVICES)):
        host, port = endpoints[index]
        target = f"[{host}]:{port}" if ":" in host else f"{host}:{port}" if host else ""
        if not host:
            status, detail = "Not configured", "Enter a device host in the sidebar."
        elif all_current:
            status, detail = results[index]
        else:
            status, detail = "Not checked", "Run the network checks for the current endpoints."
        with column.container(border=True):
            st.subheader(f"{DEVICE_ICONS[index]} {name}")
            st.code(target or "No address set", language=None)
            show_status(status, detail)
            with st.expander("Troubleshooting", icon=":material/build:"):
                st.write(help_text)
        automatic.append((name, target, status, detail))

    section(2, "Production checklist")
    st.caption("Verify each item at the desk, then mark it Pass or Fail.")
    manual = []
    for index, (column, (name, instruction, troubleshooting)) in enumerate(zip(st.columns(3), CHECKLIST)):
        with column.container(border=True):
            st.markdown(f"#### {CHECKLIST_ICONS[index]} {name}")
            st.write(instruction)
            status = st.radio(f"{name} result", ("Not checked", "Pass", "Fail"),
                              horizontal=True, label_visibility="collapsed")
            with st.expander("Troubleshooting", icon=":material/build:"):
                st.write(troubleshooting)
        manual.append((name, "", status, instruction))

    section(3, "Readiness report")
    statuses = [row[2] for row in automatic + manual]
    if "Fail" in statuses:
        verdict = "Needs attention"
        st.error(verdict, icon=":material/warning:")
    elif all(status == "Pass" for status in statuses):
        verdict = "Ready"
        st.success(verdict, icon=":material/verified:")
    else:
        verdict = "Checks incomplete"
        st.info(verdict, icon=":material/pending:")
    notes = st.text_area("Notes and follow-up actions", max_chars=2000,
                         placeholder="Anything the next volunteer or tech lead should know.")
    now = datetime.now().astimezone()
    report = make_report(now.isoformat(timespec="seconds"), verdict, volunteer, service,
                         observed if all_current else "", automatic, manual, notes)
    st.download_button("Download readiness report (CSV)", report,
                       f"rccg-readiness-{now:%Y-%m-%d}.csv", "text/csv", on_click="ignore",
                       icon=":material/download:", type="primary" if verdict == "Ready" else "secondary")

    passed = statuses.count("Pass")
    with summary:
        network, checklist, overall = st.columns(3)
        network.metric("Network", f"{[row[2] for row in automatic].count('Pass')} / {len(automatic)} passed")
        checklist.metric("Checklist", f"{[row[2] for row in manual].count('Pass')} / {len(manual)} passed")
        overall.metric("Overall", verdict)
        st.progress(passed / len(statuses), text=f"{passed} of {len(statuses)} checks passed")


if __name__ == "__main__":
    main()
