# Swinburne Portfolio Calculator

The Swinburne Portfolio Calculator is a tool that manages results in Swinburne Units that support the Portfolio concept.

---

## Current Release

Version 0.0.1 supports A three-program Python toolkit that replaces the Excel portfolio spreadsheet.
All subject-specific numbers live in a single TOML file — the Python code
never needs to change when you reuse the tool for a different semester or
a different subject entirely.

---

## Installation

The latest version of the calculator can always be installed via:

```bash
pip install swinburne_portfolio_calculator
```

Installation automatically pulls in all required dependencies as listed below. You should consider installing within
a Python Virtual Environment.

| Required Package | Reason                                                                   |
|------------------|--------------------------------------------------------------------------|
| `pydantic`       | Validation of generated models and classes                               |
| `rich`           | Manage *pretty* output and display                                       |
| `textual`        | User Interactive application to browse the Portfolio Configuration files |
| `canvasapi`      | Interact with Canvas to download/upload results                          |
| `openpyxl`       | Generation of Excel Spreadsheets                                         |

---

## Required Configuration Files

To use the Portfolio Calculator, you will need to create two configuration files that define the Portfolio calculator
process and interaction with Canvas

### Portfolio Configuration File

You need one Portfolio Configuration file for each Unit

A template for this file structure can be downloaded from: <github address here>

Once generated, this should be a public file that you can provide to students so that they can run the student Portfolio
Calculator

### Canvas Configuration File

Every user will need to generate their own Canvas Configuration file using a personal Canvas API Token. This file is 
private and should **NOT** be made public

1. Login to Canvas
2. Click on **Account** at the top left of the page
3. Select **Settings** from the menu that appears
4. Click on **+ New access token**
5. One the newly open page to create a token
   1. Enter a **Purpose** for the Access Token. This can be whatever you like but you can enter **Portfolio Calculator** if you have no imagination
   2. Set **Expires** to the date you wish the Token to expire. Setting **Never** will mean you can continue to use the token for multiple year. Setting a fixed date will require that you regenerate the token after it expires
6. Click **Generate Token**
7. The token will be displayed to screen. Copy and paste this into your Canvas Configuration file immediately. Once you leave this web page, Canvas will not allow you to view it again

The token must be pasted into your Canvas Configuration file, a template for this file structure can be downloaded from: <girhub address here

The Token itself **MUST** be kept private. This token will allow any application or user to access all of your Canvas Shells and update change anything. Do **NOT** 
provide this token to other people or students. Do not save this token in a shared directory

You may revoke your Token at any point via the **Account->Settings** page if it is compromised in any way or you no longer need it

---

## Validating the Portfolio Configuration and Browsing the Rubric

The `portfolio_chkconfig` application can be used to both validate your configuration settings and to browse the Portfolio rubric

The usage for this command is shown below

```
portfolio_chkconfig -h
usage: portfolio_chkconfig [-c CANVASAPI_CONFIG] [-n] [-h] [-v] [-V] portfolio_config

Check and validate a Portfolio TOML Configuration file. Once the format and contents of the file are validated, an interactive interface is provided to allow inspection of the Portfolio parameters and calculation process

Portfolio configuration:
  portfolio_config      Path to the Portfolio TOML Configuration file

Canvas:
  -c, --canvasapi_config CANVASAPI_CONFIG
                        Path to the TOML Configuration file containing your Canvas API Token

Output:
  -n, --no-display      Do not display Portfolio Configuration, only validate the TOML file

Extra functionality:
  -h, --help            Show this help message and exit
  -v, --verbose         Verbose mode. Causes portfolio_chkconfig to print debugging messages while running. Multiple -v options increase the verbosity. The maximum is 2.
  -V, --version         show program's version number and exit

Part of the swinburne_portfolio_calculator package (v0.0.1)
```

The following examples assume that your Portfolio configuration file is called (``abc12345.toml``) and your Canvas Configuration file is called (``canvas.toml``)

### Validating the Portfolio Configuration file structure

Execute:

```bash
portfolio_chkconfig abc12345.toml -n
```

The configuration will be loaded and validated for structure and format. If there is an error in the file contents, the program will terminate and the reason for 
failure will be printed to screen

### Validating the Portfolio Configuration for Accessing Canvas

Execute:

```bash
portfolio_chkconfig abc12345.toml -c canvas.toml -n
```

After loading and validating the Portfolio Configuration file for structure, the application will use your Canvas API Token to access Canvas and verify that the
Canvas Shell is properly configured to match the Portfolio Configuration. If there is are any errors in the Canvas setup, the program will terminate and the 
reason for failure will be printed to screen

### Browse the Portfolio Rubric

Execute:

```bash
portfolio_chkconfig abc12345.toml
```

After loading and validating the Portfolio Configuration file for structure, the application will launch a User Interactive terminal program allowing you to
browse the Rubric and see how results will be calculated

---

## Running the Calculator

The Calculator is handled by the `portfolio_results` application which has a number of command line parameters as can be seen from the usage for the application
below.

```
portfolio_results -h
usage: portfolio_results [-s ID [ID ...]] [-c CLASS [CLASS ...]] [-o] [-x PATH [FILENAME ...]] [-u] [-h] [-v] [-V] portfolio_config canvasapi_config

Portfolio Calculator - description placeholder

Portfolio configuration:
  portfolio_config      Path to the Portfolio TOML Configuration file
  canvasapi_config      Path to the TOML Configuration file containing your Canvas API Token

Canvas:
  -s, --filter-students ID [ID ...]
                        Only select specified students
  -c, --filter-classes CLASS [CLASS ...]
                        Only select students where CLASS is part of the Section Name (NOTE: If --filter-students) is also specified will select students that meet both conditions
  -o, --select-offering
                        Select from all offerings of the Unit instead of the most recent

Output:
  -x, --excel-path PATH [FILENAME ...]
                        Generate Excel Spreadsheet containing Portfolio results. PATH specifies the location to save the file. FILENAME specifies the filename (must end in ".xslx"). If not specified and filename will be created using the Unit Name in the Portfolio configuration file
                        (portfolio_config)
  -u, --upload-canvas   Upload calculated Portfolio results back to Canvas Gradebook

Extra functionality:
  -h, --help            Show this help message and exit
  -v, --verbose         Verbose mode. Causes portfolio_results to print debugging messages while running. Multiple -v options increase the verbosity. The maximum is 2.
  -V, --version         show program's version number and exit

Part of the swinburne_portfolio_calculator package (v0.0.1)
```

When running the application, the main parameters you are likely to use are:

| Parameter              | Usage                                                                                                                                                                                                                      |
|------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `portfolio_config`     | The Portfolio Configuration file as described and used above                                                                                                                                                               |
| `canvas_apiconfig`     | The Canvas API Token Configuration file as described and used above                                                                                                                                                        |
| `-c CLASS [CLASS ...]` | A list of partial strings to match Sections within the Canvas Gradebook. Most likely to be used by lab/tutorial supervisors to download a gradebook for their classes only                                                 |
| `-x PATH [FILENAME]`   | Generate an Excel Spreadsheet with the calculated Portfolio results for the selected students. One parameter is required to signify the directory in which to create the file. The second (filename) parameter is optional |
| `-u`                   | Upload calculated results back to Canvas. **NOTE: CONVENOR USE ONLY**                                                                                                                                                      |

**NOTE: The `-u` option is currently not functional**

### Common Examples

Lab supervisor to download spreadsheet for students in **Lab 1-2** for review of their class progress and save it as filename `lab2.xlsx` in the current directory.

```bash
 portfolio_results abc12345 canvas.toml -c "Lab 1-2" -x . lab2.xlsx
 ```

Convenor to download spreadsheet for all students for review and usage with all teaching staff and save it as a spreadsheet using the default filename in the 
current directory.

```bash
 portfolio_results abc12345 canvas.toml -x .
 ```

Convenor to download spreadsheet for all students for review and usage with all teaching staff and save it as a spreadsheet using the default filename in the 
current directory **AND** to upload calculated results to Canvas.

```bash
 portfolio_results abc12345 canvas.toml -x . -u
 ```

Debugging strange result for a known student (ID:123456789) to determine how the calculator arrived at their grade.

```bash
 portfolio_results abc12345 canvas.toml -s 123456789 -vv
 ```

---

## Excel Spreadsheet Format

TBA

---

## Future Work

This is not the final version of the program, edits still required:

1) Support for Special Cases (as used in TNE20002) in the Calculator, both for parsing the Portfolio Configuration file AND calculating the result
2) Support for uploading calculated results back to Canvas
3) Student GUI tool to be able to run the calculator 1) against their current results; 2) with speculative *what-if* questions for unsubmitted assessments; and 3)
   inclusion of calculation of results achievable if they complete the **Bare Minimum** tasks to **Pass** and the **Maximum Possible** results for all remaining tasks 
4) Staff GUI tool to provide similar view to student tool but with addition of student selector to browse multiple students
