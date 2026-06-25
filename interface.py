import argparse
import logging
import os
import subprocess
import sys

from pathlib import Path

from PySide6 import QtCore, QtWidgets, QtGui


def configure_analysis():
    import britekit as bk
    import hawkears as he

    bk.util.set_logging(level=logging.INFO, timestamp=False)
    cfg = he.get_config()
    cfg.infer.max_models = 3
    return he


def run_analysis(input_path: str) -> int:
    he = configure_analysis()
    print(f"HawkEars version={he.__version__}")
    print(f"Analyzing: {input_path}")
    he.commands.analyze(input_path=input_path, output_path="output", quiet=False)
    print("Analysis complete.")
    return 0


def build_analysis_command(input_path: str) -> list[str]:
    executable = sys.executable
    program_path = os.path.abspath(sys.argv[0])
    return [executable, program_path, "--run-analysis", input_path]


def start_analysis_process(input_path: str) -> subprocess.Popen:
    command = build_analysis_command(input_path)
    kwargs = {
        "cwd": os.getcwd(),
        "shell": False,
    }

    if os.name == "nt" and hasattr(subprocess, "CREATE_NEW_CONSOLE"):
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_SHOWDEFAULT
        kwargs["creationflags"] = subprocess.CREATE_NEW_CONSOLE
        kwargs["startupinfo"] = startupinfo

    return subprocess.Popen(command, **kwargs)


def stop_process(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return

    try:
        process.terminate()
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
    except Exception:
        pass


class AnalysisWindow(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HawkEars Analysis")
        self.setMinimumSize(520, 180)

        self.analysis_process: subprocess.Popen | None = None
        self.input_path = ""

        self._build_ui()
        self._setup_timer()

    def _build_ui(self):
        file_label = QtWidgets.QLabel("Input file:")
        self.file_path_label = QtWidgets.QLabel("No file selected")
        self.file_path_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)

        browse_button = QtWidgets.QPushButton("Browse...")
        browse_button.clicked.connect(self.choose_file)

        self.start_button = QtWidgets.QPushButton("Start")
        self.start_button.clicked.connect(self.start_analysis)

        self.stop_button = QtWidgets.QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop_analysis)
        self.stop_button.setEnabled(False)

        quit_button = QtWidgets.QPushButton("Quit")
        quit_button.clicked.connect(self.quit_application)

        self.status_label = QtWidgets.QLabel("Ready")
        self.status_label.setWordWrap(True)

        file_row = QtWidgets.QHBoxLayout()
        file_row.addWidget(file_label)
        file_row.addWidget(self.file_path_label, 1)
        file_row.addWidget(browse_button)

        button_row = QtWidgets.QHBoxLayout()
        button_row.addWidget(self.start_button)
        button_row.addWidget(self.stop_button)
        button_row.addWidget(quit_button)
        button_row.addStretch(1)

        layout = QtWidgets.QVBoxLayout(self)
        layout.addLayout(file_row)
        layout.addLayout(button_row)
        layout.addWidget(self.status_label)

    def _setup_timer(self):
        self.process_timer = QtCore.QTimer(self)
        self.process_timer.setInterval(500)
        self.process_timer.timeout.connect(self._poll_process)
        self.process_timer.start()

    def choose_file(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Select input file",
            str(Path.home()),
            "All Files (*.*)",
        )
        if path:
            self.input_path = path
            self.file_path_label.setText(path)
            self.status_label.setText("File selected. Ready to start.")

    def start_analysis(self):
        if self.analysis_process is not None and self.analysis_process.poll() is None:
            QtWidgets.QMessageBox.warning(self, "Already Running", "Analysis is already running.")
            return

        if not self.input_path:
            QtWidgets.QMessageBox.warning(self, "No Input File", "Choose an input file before starting.")
            return

        try:
            self.analysis_process = start_analysis_process(self.input_path)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "Launch Failed", f"Could not launch analysis process:\n{exc}")
            self.status_label.setText("Failed to start analysis.")
            return

        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.status_label.setText("Analysis started in a separate command prompt.")

    def stop_analysis(self):
        if self.analysis_process is None or self.analysis_process.poll() is not None:
            self.status_label.setText("No active analysis process.")
            self.stop_button.setEnabled(False)
            self.start_button.setEnabled(True)
            return

        stop_process(self.analysis_process)
        self.status_label.setText("Analysis process stopped.")
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.analysis_process = None

    def _poll_process(self):
        if self.analysis_process is None:
            return

        if self.analysis_process.poll() is not None:
            exit_code = self.analysis_process.returncode
            self.status_label.setText(
                f"Analysis finished with exit code {exit_code}."
            )
            self.start_button.setEnabled(True)
            self.stop_button.setEnabled(False)
            self.analysis_process = None

    def quit_application(self):
        if self.analysis_process is not None and self.analysis_process.poll() is None:
            stop_process(self.analysis_process)

        QtWidgets.QApplication.quit()

    def closeEvent(self, event: QtGui.QCloseEvent):
        if self.analysis_process is not None and self.analysis_process.poll() is None:
            stop_process(self.analysis_process)
        event.accept()


def main() -> int:
    parser = argparse.ArgumentParser(description="HawkEars analysis UI")
    parser.add_argument("--run-analysis", dest="run_analysis", help="Run analysis for the supplied file path")
    args = parser.parse_args()

    if args.run_analysis:
        return run_analysis(args.run_analysis)

    app = QtWidgets.QApplication(sys.argv)
    window = AnalysisWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
