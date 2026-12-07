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


STYLE = """
<style>
[data-testid="stMetric"] { border: 1px solid #232b38; border-radius: 8px; padding: .7rem .9rem; }
[data-testid="stMetricValue"] { font-size: 1.4rem; font-weight: 600; }
[data-testid="stMetricValue"] * { white-space: normal !important; overflow: visible !important; text-overflow: clip !important; word-break: normal !important; overflow-wrap: normal !important; }
h1 { font-size: 2rem !important; font-weight: 650 !important; }
</style>
"""


def show_status(status, detail=None):
    if status == "Pass":
        st.success(status)
    elif status == "Fail":
        st.error(status)
    else:
        st.info(status)
    if detail:
        st.caption(detail)


def main():
    st.set_page_config(page_title="RCCG Livestream Readiness", layout="wide")
    st.markdown(STYLE, unsafe_allow_html=True)
    st.caption("RCCG Media Team")
    st.title("Livestream readiness", anchor=False)
    st.write("Run your network checks and walk through the production checklist before service.")
    summary = st.container()

    sidebar = st.sidebar
    sidebar.subheader("Service details", anchor=False)
    service = sidebar.text_input("Service or event", max_chars=100)
    volunteer = sidebar.text_input("Volunteer", max_chars=100)
    sidebar.divider()
    sidebar.subheader("Device endpoints", anchor=False)
    sidebar.caption("Enter the address and a known listening TCP port for each device.")
    endpoints = []
    for index, (name, _) in enumerate(DEVICES):
        host = sidebar.text_input(f"{name} host", max_chars=253).strip()
        port = sidebar.number_input(f"{name} TCP port", 1, 65535, 80 if index == 0 else 445)
        endpoints.append((host, port))

    st.subheader("Network checks", anchor=False)
    st.caption("TCP checks run from the computer hosting this dashboard and measure reachability to the selected service port.")
    if st.button("Run network checks", type="primary",
                 disabled=not any(host for host, _ in endpoints)):
        with st.spinner("Checking device endpoints…"), ThreadPoolExecutor(max_workers=len(DEVICES)) as pool:
            results = list(pool.map(check_device, endpoints))
        st.session_state.network = (endpoints, results, datetime.now().astimezone())
    saved_endpoints, results, checked_at = st.session_state.get("network", ([], [], None))
    observed = checked_at.isoformat(timespec="seconds") if checked_at else ""
    automatic = []
    all_current = saved_endpoints == endpoints
    if all_current:
        st.caption(f"Last run at {checked_at:%H:%M:%S} on {checked_at:%d %b %Y}")
    elif not any(host for host, _ in endpoints):
        st.caption("Add a device address in the sidebar to enable the checks.")
    for index, (column, (name, help_text)) in enumerate(zip(st.columns(2), DEVICES, strict=True)):
        host, port = endpoints[index]
        target = f"[{host}]:{port}" if ":" in host else f"{host}:{port}" if host else ""
        if not host:
            status, detail = "Not configured", "Enter a device host in the sidebar."
        elif all_current:
            status, detail = results[index]
        else:
            status, detail = "Not checked", "Run the network checks for the current endpoints."
        with column.container(border=True):
            st.markdown(f"**{name}**")
            st.code(target or "No address set", language=None)
            show_status(status, detail)
            with st.expander("Troubleshooting"):
                st.write(help_text)
        automatic.append((name, target, status, detail))

    st.subheader("Production checklist", anchor=False)
    st.caption("Verify each item at the desk, then mark it Pass or Fail.")
    manual = []
    for column, (name, instruction, troubleshooting) in zip(st.columns(3), CHECKLIST, strict=True):
        with column.container(border=True):
            st.markdown(f"**{name}**")
            st.write(instruction)
            status = st.radio(f"{name} result", ("Not checked", "Pass", "Fail"),
                              horizontal=True, label_visibility="collapsed")
            with st.expander("Troubleshooting"):
                st.write(troubleshooting)
        manual.append((name, "", status, instruction))

    st.subheader("Readiness report", anchor=False)
    statuses = [row[2] for row in automatic + manual]
    if "Fail" in statuses:
        verdict = "Needs attention"
        st.error(verdict)
    elif all(status == "Pass" for status in statuses):
        verdict = "Ready"
        st.success(verdict)
    else:
        verdict = "Checks incomplete"
        st.info(verdict)
    notes = st.text_area("Notes and follow-up actions", max_chars=2000)
    now = datetime.now().astimezone()
    report = make_report(now.isoformat(timespec="seconds"), verdict, volunteer, service,
                         observed if all_current else "", automatic, manual, notes)
    st.download_button("Download readiness report (CSV)", report,
                       f"rccg-readiness-{now:%Y-%m-%d}.csv", "text/csv", on_click="ignore",
                       type="primary" if verdict == "Ready" else "secondary")

    passed = statuses.count("Pass")
    with summary:
        network, checklist, overall = st.columns(3)
        network.metric("Network", f"{[row[2] for row in automatic].count('Pass')} / {len(automatic)} passed")
        checklist.metric("Checklist", f"{[row[2] for row in manual].count('Pass')} / {len(manual)} passed")
        overall.metric("Overall", "Incomplete" if verdict == "Checks incomplete" else verdict)
        st.progress(passed / len(statuses), text=f"{passed} of {len(statuses)} checks passed")


if __name__ == "__main__":
    main()
