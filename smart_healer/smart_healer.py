from collections.abc import Iterator
from collections.abc import Sequence
import contextlib
import datetime
import json
import os
import pathlib
import re
import subprocess
import textwrap

from absl import app
import pandas as pd
from rich import live
from rich import panel


# from google3.devtools.devassist.platform.library.common.clients import prediction_service_client
# from google3.devtools.piper.contrib.python.piper_api_wrapper import piper_api_wrapper_hosted as piper_api_wrapper
# from google3.net.rpc.python import pywraprpc
# from google3.net.rpc.python import rpcutil
# from google3.net.rpc.python.contrib import rpc_retry
# from google3.pyglib.contrib import colored_logging
# from google3.pyglib.function_utils import memoize
# from google3.security.loas.lib.public.python import loas_util

GEMINI_API_KEY = "AIzaSyCH96OIVtMVC2RRaXKctg_KbrDm9p6S_5A"
GOOGLE_CLOUD_PROJECT = "pamelalozano-sandbox-249215"
cli_script_path = os.path.expanduser("scripts/start.js")
command = ["node", cli_script_path]
LUMBERMILL_ADDRESS = "blade:lumbermill-backend-prod"
GEMINI_FOR_GOOGLE_2_5_PRO = "gemini-2.5-pro"
_TIMEOUT = datetime.timedelta(minutes=10)


# See https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/shell.md#command-restriction-examples  # pylint: disable=line-too-long
def _build_gemini_cli_settings(
    additional_shell_commands: list[str] | None = None,
) -> str:
  """Builds the JSON settings string for Gemini CLI.

  Args:
    additional_shell_commands: A list of additional shell commands to allow
      Gemini CLI to run.

  Returns:
    A string containing the settings content.
  """
  core_tools: list[str] = [
      # go/keep-sorted start
      # "replace",  # The replace tool seems to be failing a lot. Re-enable if it is fixed.
      "edit",
      "find_text",
      "get_critique_analysis",
      "get_critique_comments",
      "get_sheet_content",
      "get_spreadsheets",
      "glob",
      "list_directory",
      "read_document",
      "read_file",
      "read_folder",
      "read_many_files",
      "read_sponge_test_failure_logs",
      "read_sponge_test_logs",
      "run_shell_command(add_dep)",
      "run_shell_command(blaze)",
      "run_shell_command(build_cleaner)",
      "run_shell_command(g4)",
      "run_shell_command(hg)",
      "run_shell_command(p4)",
      "run_shell_command(tap_presubmit)",
      "run_shell_command(tricorder)",
      "run_shell_command(vcstool)",
      "search_file_content",
      "search_files",
      "search_for_files_codesearch",
      "shell",
      "write_file",
      # go/keep-sorted end
  ]
  if additional_shell_commands:
    for command in additional_shell_commands:
      core_tools.append(f"run_shell_command({command})")
  settings = {
      "coreTools": core_tools,
      "selectedAuthType": "gemini-api-key",
      "excludeTools": [
          "run_shell_command(g4 files)",
          "run_shell_command(p4 files)",
          "run_shell_command(hg files)",
      ],
  }
  return json.dumps(settings, indent=2)


@contextlib.contextmanager
def temporary_file(path: pathlib.Path, contents: str) -> Iterator[None]:
  """Writes the contents to a temporary file, and then deletes it after use."""
  if path.exists() and path.read_text() != contents:
    raise ValueError("File already exists, and contains different contents. " + str(path))
  try:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
      f.write(contents)
    yield
  finally:
    if path.exists():
      path.unlink()



# def get_path(short_name):
#   return pathlib.Path(
#       "/google/src/cloud/",
#       loas_util.LOASUtil.GetDefaultUserNameNonBlockingAsString(),
#       short_name,
#       "google3",
#   )


def _call_gemini_cli(
    prompt: str,
):
  """Calls Gemini CLI using a subprocess and rich panel to generate a CL.

  Args:
    cand: The candidate to process.
    ws: The workspace to generate the CL in.
    prompt: The prompt to send to Gemini CLI.
    cl_number: The CL number to update with the Gemini CLI output.

  Returns:
    The candidate after processing.
  """
  gemini_cli_settings = _build_gemini_cli_settings()
  # piper = piper_api_wrapper.GetPiperApiWrapper()
  # try:
  #   ws = piper.GetWorkspace(workspace_name)
  # except piper_api_wrapper.NotFoundError as e:
  #   if "doesn't exist" in str(e):
  #     ws = piper.CreateWorkspace(workspace_name, "Workspace created by Smart Healer.")
  #   else:
  #     raise e
  # if not ws:
  #   raise ValueError(f"Workspace {workspace_name} not found.")
  try:
    with temporary_file(
       pathlib.Path("~/settings.json"),
        gemini_cli_settings,
    ):
      env = os.environ
      if "GEMINI_API_KEY" not in env:
        env["GEMINI_API_KEY"] = GEMINI_API_KEY
      if "GOOGLE_CLOUD_PROJECT" not in env:
        env["GOOGLE_CLOUD_PROJECT"] = GOOGLE_CLOUD_PROJECT
      if "GEMINI_MODEL" not in env:
        env["GEMINI_MODEL"] = GEMINI_FOR_GOOGLE_2_5_PRO

      # Start up subprocess for Gemini CLI. With --yolo, Gemini CLI will not
      # ask for confirmation before making changes to the workspace.
      process = subprocess.Popen(
          ["node", cli_script_path, "--yolo"],
          text=True,
          cwd="./",
          stdout=subprocess.PIPE,
          stderr=subprocess.PIPE,
          stdin=subprocess.PIPE,
          env=env,
      )
      #result = subprocess.run(command, capture_output=True, text=True, check=True)
      if not process.stdin:
        raise subprocess.CalledProcessError(
            returncode=1,
            cmd=["node", cli_script_path],
            stderr="Could not open stdin for Gemini CLI process.",
        )
      context = ""
    #   if context_file:
    #     with open(context_file, "r") as file:
    #       context = file.read()
      prompt = context + "\n" + prompt
      process.stdin.write(prompt)
      process.stdin.flush()
      stdout, stderr = process.communicate(timeout=_TIMEOUT.total_seconds())
      # Create a rich panel to display the Gemini CLI output.
      with live.Live(
          panel.Panel(
              renderable=stdout,
              title="Gemini CLI Output",
              border_style="green",
          ),
          refresh_per_second=4,
          vertical_overflow="ellipsis",
      ) as live_display:
        live_display.update(
            panel.Panel(
                renderable=stdout,
                title="Gemini CLI Output",
                border_style="green",
            )
        )
      return_code = process.returncode
      if return_code != 0:
        raise subprocess.CalledProcessError(
            return_code,
            cmd=command,
            stderr=stderr,
            output=stdout,
        )

      print("Summarizing Gemini CLI output...")
    #   formatted_thought_summary = "".join(
    #       textwrap.wrap(_summarize_gemini_cli_output(stdout), width=40)
    #   )
      formatted_output = " ".join(textwrap.wrap(stdout, width=40))
      # print(formatted_thought_summary)
      print(formatted_output)
  # We still generate a CL even if Gemini CLI times out or errors out, so that
  # the user can still potentially use the partial CL.
  except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
    print(
        f"Gemini CLI failed. Error: {e.output} {e.stderr}"
    )
    return []

def main(argv: Sequence[str]) -> None:
#   print("BUILD ID: ", argv[1])
#   result_set = GetPagePathsFromLumbermill("TAP_ID: " + argv[1])
#   if not result_set:
#     colored_logging.red_print("No errors found in the build log.")
#     return
  #errors_data_dict = {'error_message': {0: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar.soy.js //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy_pinto failed: (', 1: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar.wizn.tsx //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy___soy_to_dts failed: (', 2: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar_soy.soyh //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy failed: (', 3: 'ERROR: java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/BUILD: Compiling Soy -> java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/kixbuildingblockssidebar.soy.gss //java/com/google/apps/kix/client/features/smartcanvas/buildingblocks:kixbuildingblockssidebar_soy_css_headers_DO_NOT_USE_OR_ELSE failed: (', 4: 'ERROR: java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/BUILD: Compiling Soy -> java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/kixbuildingblockssidebar_soy_messages.xmb //java/com/google/apps/kix/client/features/smartcanvas/buildingblocks:kixbuildingblockssidebar_soy failed: (', 5: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar.soy.gss //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy_css_headers_DO_NOT_USE_OR_ELSE failed: (', 6: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar_soy_messages.xmb //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy failed: (', 7: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar.idom.soy.js //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy_pinto failed: (', 8: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar_soy_java_builders-gensrc.jar //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy_java_builders failed: (', 9: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar_soy_java_infos-gensrc.jar //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy_java_infos failed: (', 10: 'ERROR: javascript/apps/docs/buildingblocks/BUILD: Compiling Soy -> javascript/apps/docs/buildingblocks/buildingblockssidebar_soy_jbcsrc_library.jar //javascript/apps/docs/buildingblocks:buildingblockssidebar_soy_jbcsrc_library failed: (', 11: 'ERROR: java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/BUILD: Compiling Soy -> java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/kixbuildingblockssidebar.idom.soy.js //java/com/google/apps/kix/client/features/smartcanvas/buildingblocks:kixbuildingblockssidebar_soy_pinto failed: (', 12: 'ERROR: java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/BUILD: Compiling Soy -> java/com/google/apps/kix/client/features/smartcanvas/buildingblocks/kixbuildingblockssidebar.soy.js //java/com/google/apps/kix/client/features/smartcanvas/buildingblocks:kixbuildingblockssidebar_soy_pinto failed: ('}, 'file_path': {0: None, 1: None, 2: None, 3: None, 4: None, 5: None, 6: None, 7: None, 8: None, 9: None, 10: None, 11: None, 12: None}}
  # print("Result set: ", errors_data_dict)
  prompt = (
      """
An automated script previously attempted to comment out an invalid SCSS
property. This is the result of an LSC that comments out invalid properties.

Analyze the error. If a build fails, it's probably because a property is not
commented out correctly, and you should fully comment it out. If it's a test
failure like soy failure, change the comment notation to be a LOUD comment, if
it's a screenshot failure (contains `chrome-linux` or `firefox`) just uncomment
the invalid (unitless) value.
Fix only `.scss` files.

Given a dictionary of errors: {'error_message': `dictionary of errors`}. For each error in the dictionary, find the file where the error is reported and fix the error as instructed.
Given this dictionary of errors: {'error_message': {0: 'ERROR: smart_healer/test.scss: Unknown word to (CssSyntaxError)'}}.
What would you do to fix them?

"""
  )
  print(f"Prompt: {prompt}")

#   context_path = ""
#   if argv[3]:
#     context_path = argv[3]

  _call_gemini_cli(prompt)



if __name__ == "__main__":
  app.run(main)
