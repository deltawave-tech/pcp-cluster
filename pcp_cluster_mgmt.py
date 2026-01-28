#!/usr/bin/env python3

from __future__ import annotations

import argparse
import dataclasses as dc
import enum
import json
import logging
import pathlib
import subprocess
import sys
import time
import typing

_LOG_LEVEL_NAMES = [
    logging.getLevelName(level)
    for level in [
        logging.CRITICAL,
        logging.ERROR,
        logging.WARNING,
        logging.INFO,
        logging.DEBUG,
    ]
]

logger = logging.getLogger(__name__)


class NodeRole(enum.StrEnum):
    SHEPHERD = "shepherd"
    WORKER = "worker"


class NodeInClusterJson(typing.TypedDict):
    name: str
    ip: str
    role: typing.Literal["worker", "shepherd"]
    num_workers: int
    backend: typing.Literal["cuda", "cpu", "rocm"]
    target: None | str


@dc.dataclass(frozen=True)
class Node:
    name: str
    ip: str
    role: NodeRole
    num_workers: int
    backend: str
    target: str | None = None

    def ssh(self, remote_user: str, cmd: str, **kwargs) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                "ssh",
                "-o",
                "StrictHostKeyChecking=no",
                "-o",
                "UserKnownHostsFile=/dev/null",
                f"{remote_user}@{self.ip}",
                cmd,
            ],
            **kwargs,
        )

    def scp(
        self, remote_user: str, src: pathlib.Path, dest: str, **kwargs
    ) -> subprocess.CompletedProcess:
        logger.debug("Copying %s to %s", src.name, self.name)
        return subprocess.run(
            [
                "scp",
                "-o",
                "StrictHostKeyChecking=no",
                "-o",
                "UserKnownHostsFile=/dev/null",
                str(src),
                f"{remote_user}@{self.ip}:{dest}",
            ],
            check=True,
            timeout=120,
        )

    @classmethod
    def from_cluster_json(cls, obj: NodeInClusterJson) -> Node:
        role = NodeRole(obj["role"])
        return cls(
            obj["name"],
            obj["ip"],
            role,
            obj["num_workers"],
            obj["backend"],
            obj.get("target"),
        )


def main(argv: list[str] = sys.argv[1:]) -> int:
    parser = build_argparser()
    args = parser.parse_args(argv)
    configure_logging(args)
    logger.debug("Parsed args: %r", args)

    cmd = args.cmd_class.construct_from_args(args)

    ret_code = cmd.run()
    sys.exit(ret_code)


def read_cluster_json(cluster_json: pathlib.Path) -> list[Node]:
    cluster = typing.cast(list[NodeInClusterJson], json.load(open(cluster_json)))
    logger.debug("Loaded cluster.json:\n%s", cluster)
    nodes = list(map(Node.from_cluster_json, cluster))
    logger.debug("Parsed nodes: %r", nodes)
    return nodes


def build_argparser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Performa a pcp training run")
    parser.add_argument(
        "-l",
        "--log-level",
        default=logging.getLevelName(logging.INFO),
        choices=_LOG_LEVEL_NAMES,
        help="Set the level which should be used for logging. Default: %(default)s",
    )
    parser.add_argument(
        "--cluster-json",
        default="cluster.json",
        type=pathlib.Path,
        help="Path to the cluster.json file. Default: %(default)s",
    )
    parser.add_argument(
        "--remote-user",
        default="training",
        help="The remote user to login and use for training",
    )
    subparsers = parser.add_subparsers()

    # Register all command subparsers
    Configure.add_subparser(subparsers)
    CheckSsh.add_subparser(subparsers)
    CheckBootstrap.add_subparser(subparsers)
    StartTraining.add_subparser(subparsers)
    WaitForTraining.add_subparser(subparsers)
    CollectLogs.add_subparser(subparsers)
    RunCmd.add_subparser(subparsers)

    return parser


def configure_logging(args: argparse.Namespace) -> None:
    logging.basicConfig(
        stream=sys.stderr,
        level=args.log_level,
    )
    logger.debug("Logging configured")


@dc.dataclass(frozen=True)
class Configure:
    cluster_json: pathlib.Path
    training_json: pathlib.Path
    remote_user: str

    @classmethod
    def add_subparser(cls, subparsers) -> None:
        p = subparsers.add_parser(
            "configure",
            help="Configure all nodes in the cluster",
        )
        p.set_defaults(cmd_class=cls)
        p.add_argument(
            "--training-json",
            default="training.json",
            type=pathlib.Path,
            help="Path to the training.json file. Default: %(default)s",
        )

    @classmethod
    def construct_from_args(cls, args: argparse.Namespace) -> Configure:
        return cls(
            cluster_json=args.cluster_json,
            training_json=args.training_json,
            remote_user=args.remote_user,
        )

    def run(self) -> int:
        logger.info("Distributing cluster configuration and training data")
        nodes = read_cluster_json(self.cluster_json)
        user = self.remote_user

        # Read training.json to find model and data files
        training_config = json.load(open(self.training_json))
        logger.debug("Loaded training config: %s", training_config)

        model_path = training_config["model_path"]
        data_path = training_config["data_path"]

        # Resolve paths relative to training.json location
        training_json_dir = self.training_json.parent

        # Collect files to copy
        files_to_copy = [self.cluster_json, self.training_json]

        model_file = training_json_dir / model_path
        if not model_file.exists():
            logger.error("Model file not found: %s", model_file)
            return 1
        logger.info("Found model file: %s", model_file)
        files_to_copy.append(model_file)

        data_file = training_json_dir / data_path
        run_fetch_script = None
        # Check if it's a regular file
        if data_file.exists() and data_file.is_file():
            logger.info("Found data file: %s", data_file)
            files_to_copy.append(data_file)
        # Check if there's a .fetch script for this data
        elif (data_file.parent / f"{data_path}.fetch").exists():
            fetch_script = data_file.parent / f"{data_path}.fetch"
            logger.info("Found data fetch script: %s", fetch_script)
            files_to_copy.append(fetch_script)
            run_fetch_script = fetch_script
        else:
            logger.error("Data file/script not found: %s", data_file)
            return 2

        # Configure each node
        for node in nodes:
            logger.info("Configuring %s (%s)", node.name, node.ip)

            # Create training directory
            node.ssh(user, "mkdir -p training", check=True, timeout=10)

            # Copy all files
            for file_path in files_to_copy:
                node.scp(user, file_path, "training/", check=True, timeout=120)

            # Write node's own IP
            node.ssh(user, f"echo '{node.ip}' > training/self", check=True, timeout=5)

            # If there's a .fetch script, execute it
            if run_fetch_script is not None:
                logger.info("Executing data fetch script on %s", node.name)
                node.ssh(
                    user,
                    f"cd training && bash {fetch_script.name}",
                    check=True,
                    timeout=600,
                )
                logger.info("✓ Data fetch completed on %s", node.name)

            logger.info("✓ %s configured", node.name)

        # Generate and deploy systemd unit files
        logger.info("Generating systemd service units")

        # Find shepherd and calculate total workers
        shepherd = next((n for n in nodes if n.role == NodeRole.SHEPHERD), None)
        if not shepherd:
            logger.error("No shepherd node found in cluster")
            return 3

        total_workers = sum(n.num_workers for n in nodes)
        logger.info("Total workers: %d", total_workers)

        # Deploy shepherd service on shepherd node
        logger.info("Deploying shepherd service on %s", shepherd.name)
        shepherd_unit = self._generate_shepherd_unit(total_workers)
        shepherd.ssh(
            user, "mkdir -p /home/training/.config/systemd/user", check=True, timeout=10
        )

        shepherd.ssh(
            user,
            "cat > .config/systemd/user/pcp-shepherd.service",
            input=shepherd_unit.encode(),
            check=True,
            timeout=10,
        )
        shepherd.ssh(user, "systemctl --user daemon-reload", check=True, timeout=10)
        logger.info("✓ Shepherd service deployed")

        # Deploy worker services on all nodes with workers
        for node in nodes:
            if node.num_workers <= 0:
                continue

            logger.info(
                "Deploying %d worker service(s) on %s", node.num_workers, node.name
            )
            shepherd_ip = shepherd.ip
            if node.role == NodeRole.SHEPHERD:
                shepherd_ip = "127.0.0.1"

            node.ssh(
                user,
                "mkdir -p /home/training/.config/systemd/user",
                check=True,
                timeout=10,
            )

            # Generate and deploy individual worker service for each device
            for device_id in range(node.num_workers):
                worker_unit = self._generate_worker_unit(
                    shepherd_ip, device_id, node.backend, node.target
                )
                node.ssh(
                    user,
                    f"cat > .config/systemd/user/pcp-worker-{device_id}.service",
                    input=worker_unit.encode(),
                    check=True,
                    timeout=10,
                )
                logger.debug("✓ Worker service %d deployed on %s", device_id, node.name)

            node.ssh(user, "systemctl --user daemon-reload", check=True, timeout=10)
            logger.info(
                "✓ %d worker service(s) deployed on %s", node.num_workers, node.name
            )

        logger.info("All nodes configured successfully!")
        return 0

    def _generate_shepherd_unit(self, total_workers: int) -> str:
        """Generate systemd unit file for shepherd service."""
        return "\n".join(
            [
                "[Unit]",
                "Description=PCP Shepherd Process",
                "After=network.target",
                "",
                "[Service]",
                "Type=simple",
                "WorkingDirectory=%h/training",
                "ExecStart=/nix/var/nix/profiles/default/bin/pcp --supervise"
                " -- --shepherd --no-dashboard --terminate"
                f" --config {self.training_json}"
                f" --host 0.0.0.0 --port 8080 --workers {total_workers}",
                "StandardOutput=journal",
                "StandardError=journal",
                "",
                "[Install]",
                "WantedBy=default.target",
            ]
        )

    @staticmethod
    def _generate_worker_unit(
        shepherd_ip: str, device_id: int, backend: str, target: str | None
    ) -> str:
        """Generate systemd unit file for a single worker service."""
        # Build the command with optional target flag
        cmd_parts = [
            "/nix/var/nix/profiles/default/bin/pcp",
            "--worker",
            f"--device-id {device_id}",
            f"--connect {shepherd_ip}:8080",
            f"--backend {backend}",
        ]
        if target:
            cmd_parts.append(f"--target {target}")

        exec_start = " ".join(cmd_parts)

        return "\n".join(
            [
                "[Unit]",
                f"Description=PCP Worker {device_id}",
                "After=network.target",
                "",
                "[Service]",
                "Type=simple",
                "WorkingDirectory=%h/training",
                f"ExecStart={exec_start}",
                "StandardOutput=journal",
                "StandardError=journal",
                "",
                "[Install]",
                "WantedBy=default.target",
            ]
        )


@dc.dataclass(frozen=True)
class CheckSsh:
    cluster_json: pathlib.Path
    remote_user: str
    timeout: int
    poll_interval: int

    @classmethod
    def add_subparser(cls, subparsers) -> None:
        p = subparsers.add_parser(
            "check-ssh",
            help="Check if all nodes are reachable via SSH",
        )
        p.set_defaults(cmd_class=cls)
        p.add_argument(
            "--timeout",
            default=300,
            type=int,
            help="Maximum time in seconds to wait for SSH. Default: %(default)s",
        )
        p.add_argument(
            "--poll-interval",
            default=5,
            type=int,
            help="Time in seconds between checks. Default: %(default)s",
        )

    @classmethod
    def construct_from_args(cls, args: argparse.Namespace) -> CheckSsh:
        return cls(
            cluster_json=args.cluster_json,
            remote_user=args.remote_user,
            timeout=args.timeout,
            poll_interval=args.poll_interval,
        )

    def check_node_ssh(self, node: Node) -> bool:
        """Check if a node is reachable via SSH.

        Returns True if SSH connection succeeds, False otherwise.
        """
        result = node.ssh(self.remote_user, "echo OK", capture_output=True, timeout=10)
        return result.returncode == 0

    def run(self) -> int:
        logger.info("Checking SSH connectivity to all nodes")
        nodes = read_cluster_json(self.cluster_json)

        start_time = time.time()
        pending_nodes = set(nodes)

        while pending_nodes:
            elapsed = time.time() - start_time
            if elapsed > self.timeout:
                logger.error("Timeout reached after %d seconds", self.timeout)
                logger.error(
                    "Nodes still unreachable: %s", [n.name for n in pending_nodes]
                )
                return 1

            logger.info(
                "Checking %d node(s)... (%.0fs elapsed)", len(pending_nodes), elapsed
            )

            reachable_nodes = set()
            for node in pending_nodes:
                try:
                    if self.check_node_ssh(node):
                        logger.info("✓ %s (%s) - SSH available", node.name, node.ip)
                        reachable_nodes.add(node)
                    else:
                        logger.debug(
                            "✗ %s (%s) - SSH not available yet", node.name, node.ip
                        )
                except subprocess.TimeoutExpired:
                    logger.warning("Timeout checking %s (%s)", node.name, node.ip)
                except Exception as e:
                    logger.warning("Error checking %s (%s): %s", node.name, node.ip, e)

            pending_nodes -= reachable_nodes

            if pending_nodes:
                logger.info(
                    "Waiting %d seconds before next check...", self.poll_interval
                )
                time.sleep(self.poll_interval)

        logger.info("All nodes are reachable via SSH!")
        return 0


@dc.dataclass(frozen=True)
class CheckBootstrap:
    cluster_json: pathlib.Path
    remote_user: str
    timeout: int
    poll_interval: int

    @classmethod
    def add_subparser(cls, subparsers) -> None:
        p = subparsers.add_parser(
            "check-bootstrap",
            help="Check if cloud-init bootstrap completed on all nodes",
        )
        p.set_defaults(cmd_class=cls)
        p.add_argument(
            "--timeout",
            default=2400,
            type=int,
            help="Maximum time in seconds to wait for bootstrap. Default: %(default)s",
        )
        p.add_argument(
            "--poll-interval",
            default=10,
            type=int,
            help="Time in seconds between checks. Default: %(default)s",
        )

    @classmethod
    def construct_from_args(cls, args: argparse.Namespace) -> CheckBootstrap:
        return cls(
            cluster_json=args.cluster_json,
            remote_user=args.remote_user,
            timeout=args.timeout,
            poll_interval=args.poll_interval,
        )

    def check_node_bootstrap(self, node: Node) -> bool:
        """Check if bootstrap is complete on a single node.

        Returns True if cloud-init completed successfully and /var/log/bootstrap-ok exists.
        Raises an exception if cloud-init failed.
        """
        # First check cloud-init status
        result = node.ssh(
            self.remote_user,
            "cloud-init status --long",
            capture_output=True,
            timeout=15,
        )

        if result.returncode == 0:
            output = result.stdout.decode("utf-8").strip()

            # Check if cloud-init has finished
            if "status: done" in output:
                # Cloud-init finished, now check for bootstrap-ok file
                result = node.ssh(
                    self.remote_user,
                    "test -f /var/log/bootstrap-ok",
                    capture_output=True,
                    timeout=15,
                )
                if result.returncode == 0:
                    return True
                else:
                    # Cloud-init done but no bootstrap-ok file - check for errors
                    logger.warning(
                        "%s (%s) - cloud-init done but bootstrap-ok missing, checking logs",
                        node.name,
                        node.ip,
                    )
                    return False
            elif "status: running" in output:
                logger.debug("%s (%s) - cloud-init still running", node.name, node.ip)
                return False
            else:
                logger.error(
                    "%s (%s) - cloud-init failed or status unknown: %s",
                    node.name,
                    node.ip,
                    output,
                )
                raise RuntimeError(f"Cloud-init failed on {node.name}")

        # If cloud-init status command failed, fall back to checking bootstrap-ok
        logger.debug(
            "%s (%s) - could not check cloud-init status, checking bootstrap-ok",
            node.name,
            node.ip,
        )
        result = node.ssh(
            self.remote_user,
            "test -f /var/log/bootstrap-ok",
            capture_output=True,
            timeout=15,
        )
        return result.returncode == 0

    def run(self) -> int:
        logger.info("Checking bootstrap status on all nodes")
        nodes = read_cluster_json(self.cluster_json)

        start_time = time.time()
        pending_nodes = set(nodes)

        while pending_nodes:
            elapsed = time.time() - start_time
            if elapsed > self.timeout:
                logger.error("Timeout reached after %d seconds", self.timeout)
                logger.error("Nodes still pending: %s", [n.name for n in pending_nodes])
                return 1

            logger.info(
                "Checking %d node(s)... (%.0fs elapsed)", len(pending_nodes), elapsed
            )

            completed_nodes = set()
            for node in pending_nodes:
                try:
                    if self.check_node_bootstrap(node):
                        logger.info(
                            "✓ %s (%s) - bootstrap complete", node.name, node.ip
                        )
                        completed_nodes.add(node)
                    else:
                        logger.debug(
                            "✗ %s (%s) - still bootstrapping", node.name, node.ip
                        )
                except Exception as e:
                    logger.error("Error checking %s (%s): %s", node.name, node.ip, e)
                    return 1

            pending_nodes -= completed_nodes

            if pending_nodes:
                logger.info(
                    "Waiting %d seconds before next check...", self.poll_interval
                )
                time.sleep(self.poll_interval)

        logger.info("All nodes bootstrapped successfully!")
        return 0


@dc.dataclass(frozen=True)
class StartTraining:
    cluster_json: pathlib.Path
    remote_user: str

    @classmethod
    def add_subparser(cls, subparsers) -> None:
        p = subparsers.add_parser(
            "start-training",
            help="Start the distributed training via systemd services",
        )
        p.set_defaults(cmd_class=cls)

    @classmethod
    def construct_from_args(cls, args: argparse.Namespace) -> StartTraining:
        return cls(
            cluster_json=args.cluster_json,
            remote_user=args.remote_user,
        )

    def run(self) -> int:
        logger.info("Starting distributed training via systemd")
        nodes = read_cluster_json(self.cluster_json)

        # Find shepherd node
        shepherd = next((n for n in nodes if n.role == NodeRole.SHEPHERD), None)
        if not shepherd:
            logger.error("No shepherd node found in cluster")
            return 1

        # Start shepherd service
        logger.info("Starting shepherd service on %s (%s)", shepherd.name, shepherd.ip)
        shepherd.ssh(
            self.remote_user,
            "systemctl --user start pcp-shepherd.service",
            check=True,
            timeout=30,
        )
        logger.info("✓ Shepherd service started")

        # Start worker services on all nodes with workers
        for node in nodes:
            if node.num_workers <= 0:
                logger.warning("Will not start training on %s", node.name)
                continue

            logger.info(
                "Starting %d worker service(s) on %s (%s)",
                node.num_workers,
                node.name,
                node.ip,
            )

            # Start each individual worker service
            for device_id in range(node.num_workers):
                node.ssh(
                    self.remote_user,
                    f"systemctl --user start pcp-worker-{device_id}.service",
                    check=True,
                    timeout=30,
                )
                logger.debug("✓ Worker %d started on %s", device_id, node.name)

            logger.info(
                "✓ %d worker service(s) started on %s", node.num_workers, node.name
            )

        logger.info("All training services started successfully!")
        logger.info("")
        logger.info("Monitor services with:")
        logger.info("  systemctl --user status pcp-shepherd.service  (on shepherd)")
        logger.info(
            "  systemctl --user status 'pcp-worker-*.service'  (on worker nodes)"
        )
        logger.info("")
        logger.info("View logs with:")
        logger.info("  journalctl --user -u pcp-shepherd.service -f  (on shepherd)")
        logger.info(
            "  journalctl --user -u 'pcp-worker-*.service' -f  (on worker nodes)"
        )
        return 0


@dc.dataclass(frozen=True)
class WaitForTraining:
    cluster_json: pathlib.Path
    training_json: pathlib.Path
    remote_user: str
    timeout: int | None
    poll_interval: int
    keywords: list[str]

    @classmethod
    def add_subparser(cls, subparsers) -> None:
        p = subparsers.add_parser(
            "wait-for-training",
            help="Wait for the training to finish by monitoring the shepherd service",
        )
        p.set_defaults(cmd_class=cls)
        p.add_argument(
            "--training-json",
            default="training.json",
            type=pathlib.Path,
            help="Path to the training.json file. Default: %(default)s",
        )
        p.add_argument(
            "--timeout",
            default=None,
            type=int,
            # TODO Should we better read this from cluster.json?
            help="Maximum time in seconds to wait. 0 means no timeout. "
            "If not specified, will use 'training_timeout' from training.json or default to 0.",
        )
        p.add_argument(
            "--poll-interval",
            default=30,
            type=int,
            help="Time in seconds between checks. Default: %(default)s",
        )
        p.add_argument(
            "--keywords",
            nargs="*",
            default=["Epoch", "InnerLoopComplete"],
            help="Keywords to highlight in logs. Default: %(default)s",
        )

    @classmethod
    def construct_from_args(cls, args: argparse.Namespace) -> "WaitForTraining":
        return cls(
            cluster_json=args.cluster_json,
            training_json=args.training_json,
            remote_user=args.remote_user,
            timeout=args.timeout,
            poll_interval=args.poll_interval,
            keywords=args.keywords,
        )

    def check_service_status(self, node: Node) -> tuple[bool, str]:
        """Check if the shepherd service is still running.

        Returns:
            Tuple of (is_running, status_output)
            - is_running: True if service is active/activating, False otherwise
            - status_output: The service status string
        """
        # Check if service is active
        result = node.ssh(
            self.remote_user,
            "systemctl --user is-active pcp-shepherd.service",
            capture_output=True,
            timeout=15,
        )
        status = result.stdout.decode("utf-8").strip() if result.stdout else "unknown"

        # Service is running if status is "active" or "activating"
        is_running = status in ("active", "activating")

        return is_running, status

    def get_journal_tail(self, node: Node, lines: int = 50) -> list[str]:
        """Get the last N lines from the shepherd service journal.

        Returns:
            List of log lines (may be empty if journal is unavailable)
        """
        result = node.ssh(
            self.remote_user,
            f"journalctl --user -u pcp-shepherd.service -n {lines} --no-pager",
            capture_output=True,
            timeout=15,
        )

        if result.returncode == 0 and result.stdout:
            lines_output = (
                result.stdout.decode("utf-8", errors="replace").strip().split("\n")
            )
            return lines_output
        return []

    def check_keywords_in_lines(self, lines: list[str]) -> list[tuple[str, str]]:
        """Check if any keywords appear in the log lines.

        Returns:
            List of tuples (keyword, matching_line) for lines containing keywords
        """
        matches = []
        for line in lines:
            for keyword in self.keywords:
                if keyword.lower() in line.lower():
                    matches.append((keyword, line))
        return matches

    def check_worker_services_status(
        self, nodes: list[Node]
    ) -> dict[str, dict[int, tuple[str, str]]]:
        """Check status of all worker services across all nodes.

        Returns:
            Dict mapping node name to dict of device_id: (status, last_log_line)
        """
        worker_statuses = {}
        for node in nodes:
            if node.num_workers <= 0:
                continue

            node_statuses = {}
            for device_id in range(node.num_workers):
                # Get service status
                result = node.ssh(
                    self.remote_user,
                    f"systemctl --user is-active pcp-worker-{device_id}.service",
                    capture_output=True,
                    timeout=15,
                )
                status = (
                    result.stdout.decode("utf-8").strip()
                    if result.stdout
                    else "unknown"
                )

                # Get last log line
                log_result = node.ssh(
                    self.remote_user,
                    f"journalctl --user -u pcp-worker-{device_id}.service -n 1 --no-pager -o cat",
                    capture_output=True,
                    timeout=15,
                )
                last_log = (
                    log_result.stdout.decode("utf-8", errors="replace").strip()
                    if log_result.returncode == 0 and log_result.stdout
                    else ""
                )

                node_statuses[device_id] = (status, last_log)

            worker_statuses[node.name] = node_statuses

        return worker_statuses

    def run(self) -> int:
        logger.info("Waiting for training to finish")
        nodes = read_cluster_json(self.cluster_json)

        # Read training config to get timeout if not specified via CLI
        timeout = self.timeout
        if timeout is None:
            try:
                training_config = json.load(open(self.training_json))
                timeout = training_config.get("training_timeout", 0)
                logger.info("Using timeout from training.json: %d seconds", timeout)
            except Exception as e:
                logger.warning("Could not read timeout from training.json: %s", e)
                timeout = 0
                logger.info("Using default timeout: 0 (no timeout)")
        else:
            logger.info("Using timeout from command line: %d seconds", timeout)

        # Find shepherd node
        shepherd = next((n for n in nodes if n.role == NodeRole.SHEPHERD), None)
        if shepherd is None:
            logger.error("No shepherd node found in cluster")
            return 1

        logger.info(
            "Monitoring shepherd service on %s (%s)", shepherd.name, shepherd.ip
        )

        start_time = time.time()

        while True:
            elapsed = time.time() - start_time

            # Check timeout (0 means no timeout)
            if timeout > 0 and elapsed > timeout:
                logger.error("Timeout reached after %d seconds", timeout)
                return 1

            try:
                is_running, status = self.check_service_status(shepherd)

                if not is_running:
                    logger.info("Shepherd service has stopped with status: %s", status)

                    # Get the exit status to determine success/failure
                    result = shepherd.ssh(
                        self.remote_user,
                        "systemctl --user show -p ExecMainStatus pcp-shepherd.service",
                        capture_output=True,
                        timeout=15,
                    )

                    if result.returncode == 0:
                        exec_status = result.stdout.decode("utf-8").strip()
                        logger.info("Service exit status: %s", exec_status)

                        # ExecMainStatus=0 means success
                        if "ExecMainStatus=0" in exec_status:
                            logger.info("Training completed successfully!")
                            return 0
                        else:
                            logger.error("Training failed or was terminated")
                            return 2
                    else:
                        logger.warning(
                            "Could not determine exit status, assuming failure"
                        )
                        return 2

                # Service is still running - get journal logs
                logger.info(
                    "Training in progress (status: %s, %.0fs elapsed)...",
                    status,
                    elapsed,
                )

                # Fetch and display last 5 lines from journal
                journal_lines = self.get_journal_tail(shepherd)
                if journal_lines != []:
                    logger.info("Last 5 journal lines:")
                    for line in journal_lines[-5:]:
                        logger.info("  %s", line)

                    # Check for keywords in the journal output
                    keyword_matches = self.check_keywords_in_lines(journal_lines)
                    if keyword_matches:
                        for keyword, line in keyword_matches:
                            logger.warning("  [%s] %s", keyword, line.strip())
                else:
                    logger.debug("No journal entries available")

                # Check worker service statuses
                worker_statuses = self.check_worker_services_status(nodes)
                if worker_statuses:
                    logger.info("Worker service statuses:")
                    for node_name, device_statuses in worker_statuses.items():
                        for device_id, (
                            worker_status,
                            last_log,
                        ) in device_statuses.items():
                            logger.info(
                                "  %s worker-%d: %s",
                                node_name,
                                device_id,
                                worker_status,
                            )
                            if last_log:
                                logger.info("    Last log: %s", last_log)

                            # Check if worker has crashed
                            if worker_status in ("failed", "inactive"):
                                logger.error(
                                    "Worker %s-%d has crashed (status: %s)",
                                    node_name,
                                    device_id,
                                    worker_status,
                                )
                                return 2

            except subprocess.TimeoutExpired:
                logger.warning("Timeout checking service status on %s", shepherd.name)
            except Exception as e:
                logger.error("Error checking service status: %s", e)
                return 3

            # Wait before next check
            logger.debug("Waiting %d seconds before next check...", self.poll_interval)
            time.sleep(self.poll_interval)


@dc.dataclass(frozen=True)
class CollectLogs:
    cluster_json: pathlib.Path
    remote_user: str
    output_dir: pathlib.Path

    @classmethod
    def add_subparser(cls, subparsers) -> None:
        p = subparsers.add_parser(
            "collect-logs",
            help="Collect logs from all training services",
        )
        p.set_defaults(cmd_class=cls)
        p.add_argument(
            "--output-dir",
            default="logs",
            type=pathlib.Path,
            help="Directory to save logs to. Default: %(default)s",
        )

    @classmethod
    def construct_from_args(cls, args: argparse.Namespace) -> "CollectLogs":
        return cls(
            cluster_json=args.cluster_json,
            remote_user=args.remote_user,
            output_dir=args.output_dir,
        )

    def fetch_service_log(self, node: Node, service_name: str) -> str:
        """Fetch the complete journal log for a service.

        Returns:
            The log content as a string (may be empty if unavailable)
        """
        result = node.ssh(
            self.remote_user,
            f"journalctl --user -u {service_name} --no-pager",
            capture_output=True,
            timeout=60,
        )

        if result.returncode == 0 and result.stdout:
            return result.stdout.decode("utf-8", errors="replace")
        return ""

    def run(self) -> int:
        logger.info("Collecting logs from all training services")
        nodes = read_cluster_json(self.cluster_json)

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Saving logs to: %s", self.output_dir.absolute())

        # Find shepherd node
        shepherd = next((n for n in nodes if n.role == NodeRole.SHEPHERD), None)
        if shepherd:
            logger.info("Collecting shepherd logs from %s", shepherd.name)
            shepherd_log = self.fetch_service_log(shepherd, "pcp-shepherd.service")
            if shepherd_log:
                log_file = self.output_dir / "shepherd.log"
                log_file.write_text(shepherd_log)
                logger.info("✓ Saved shepherd log to %s", log_file)
            else:
                logger.warning("No shepherd logs available")
        else:
            logger.warning("No shepherd node found")

        # Collect worker logs from all nodes
        for node in nodes:
            if node.num_workers <= 0:
                continue

            logger.info(
                "Collecting logs from %d worker(s) on %s", node.num_workers, node.name
            )

            for device_id in range(node.num_workers):
                service_name = f"pcp-worker-{device_id}.service"
                worker_log = self.fetch_service_log(node, service_name)

                if worker_log:
                    log_file = self.output_dir / f"{node.name}-worker-{device_id}.log"
                    log_file.write_text(worker_log)
                    logger.info("✓ Saved %s log to %s", service_name, log_file)
                else:
                    logger.warning(
                        "No logs available for %s on %s", service_name, node.name
                    )

        logger.info("Log collection complete!")
        return 0


@dc.dataclass(frozen=True)
class RunCmd:
    cluster_json: pathlib.Path
    remote_user: str
    command: str

    @classmethod
    def add_subparser(cls, subparsers) -> None:
        p = subparsers.add_parser(
            "run-cmd",
            help="Execute a command on all cluster nodes",
        )
        p.set_defaults(cmd_class=cls)
        p.add_argument(
            "command",
            help="Command to execute on all nodes",
        )

    @classmethod
    def construct_from_args(cls, args: argparse.Namespace) -> "RunCmd":
        return cls(
            cluster_json=args.cluster_json,
            remote_user=args.remote_user,
            command=args.command,
        )

    def run(self) -> int:
        logger.info("Executing command on all nodes: %s", self.command)
        nodes = read_cluster_json(self.cluster_json)

        failed_nodes = []
        for node in nodes:
            logger.info("Running on %s (%s)", node.name, node.ip)
            try:
                result = node.ssh(
                    self.remote_user,
                    self.command,
                    capture_output=True,
                    timeout=60,
                )

                if result.returncode == 0:
                    logger.info("✓ %s completed successfully", node.name)
                    if result.stdout:
                        print(f"[{node.name}] stdout:")
                        print(result.stdout.decode("utf-8"))
                    if result.stderr:
                        print(f"[{node.name}] stderr:")
                        print(result.stderr.decode("utf-8"))
                else:
                    logger.error(
                        "✗ %s failed with exit code %d", node.name, result.returncode
                    )
                    if result.stdout:
                        print(f"[{node.name}] stdout:")
                        print(result.stdout.decode("utf-8"))
                    if result.stderr:
                        print(f"[{node.name}] stderr:")
                        print(result.stderr.decode("utf-8"))
                    failed_nodes.append(node.name)
            except subprocess.TimeoutExpired:
                logger.error("✗ %s timed out", node.name)
                failed_nodes.append(node.name)
            except Exception as e:
                logger.error("✗ %s error: %s", node.name, e)
                failed_nodes.append(node.name)

        if failed_nodes:
            logger.error("Command failed on nodes: %s", failed_nodes)
            return 1

        logger.info("Command executed successfully on all nodes!")
        return 0


if __name__ == "__main__":
    main()
