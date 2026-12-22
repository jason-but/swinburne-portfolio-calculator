# Swinburne Portfolio Calculator

The Swinburne Portfolio Calculator is a tool that manages results in Swinburne Units that support the Portfolio concept.

---

## Current Release

Version 0.0.1 supports four separate applications to replace the previous Excel portfolio spreadsheet. All unit-specific details live in a single TOML file.
Two applications support a graphical interface to 1) examine the Portfolio Rubric; and 2) provide an interactive calculator to play with current and projected
results. The other two applications are used by academic staff to 1) develop the rubric TOML file; and 2) calculate and push results back to Canvas.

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
| `canvasresults`  | Interact with Canvas to download/upload results                          |
| `nicegui`        | Framework to provide cross-platform graphical user interface             |
| `openpyxl`       | Generation of Excel Spreadsheets                                         |
| `pydantic`       | Validation of generated models and classes                               |
| `pywebview`      | Allow local application for GUI                                          |
| `rich`           | Manage *pretty* output and display                                       |
| `textual`        | User Interactive application to browse the Portfolio Configuration files |


More detailed installation instructions available at the Project Wiki:
 - [Python Requirements](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Python-Requirements)
 - [Creating a Virtual Environment](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Creating-a-Virtual-Environment)
 - [Installing the Calculator](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Installing-the-Calculator)

---

## Required Configuration Files

To use the Portfolio Calculator, you will need to create two configuration files that define the Portfolio calculator
process and interaction with Canvas

### Portfolio Configuration File

To be created by the Unit Convenor and provided to other users.

A template for this file can be downloaded from: https://github.com/jason-but/swinburne-portfolio-calculator/blob/master/portfolio_template.toml

Detailed instructions for preparing and validating the file are at the Wiki:
 - [Portfolio Rubric File](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Creating-the-Portfolio-Rubric-File)
 - [Portfolio Configuration Validation](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Portfolio-Configuration-Validator)

Once generated, this should be a public file that you can provide to students so that they can run the student Portfolio
Calculator

### Canvas Configuration File

Every user will need to generate their own Canvas Configuration file using a personal Canvas API Token. This file is 
private and should **NOT** be made public

Brief instructions for creating this file are below, more detailed instructions available at the Wiki: [Canvas API Token File](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Creating-the-Canvas-Configuration-File)

1. Login to Canvas
2. Click on **Account** at the top left of the page
3. Select **Settings** from the menu that appears
4. Click on **+ New access token**
5. One the newly open page to create a token
   1. Enter a **Purpose** for the Access Token. This can be whatever you like but you can enter **Portfolio Calculator** if you have no imagination
   2. Set **Expires** to the date you wish the Token to expire. Setting **Never** will mean you can continue to use the token for multiple year. Setting a fixed date will require that you regenerate the token after it expires
6. Click **Generate Token**
7. The token will be displayed to screen. Copy and paste this into your Canvas Configuration file immediately. Once you leave this web page, Canvas will not allow you to view it again

The token must be pasted into your Canvas Configuration file, a template for this file structure can be downloaded from: https://github.com/jason-but/swinburne-portfolio-calculator/blob/master/canvas_template.toml

The Token itself **MUST** be kept private. This token will allow any application or user to access all of your Canvas Shells and update change anything. Do **NOT** 
provide this token to other people or students. Do not save this token in a shared directory

You may revoke your Token at any point via the **Account->Settings** page if it is compromised in any way or you no longer need it

---

## Student and Staff Applications

### Portfolio Rubric Viewer

Brief instructions follow, more detailed instructions at the Wiki: [Portfolio Rubric Viewer](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Portfolio-Rubric-Viewer)

The **Portfolio Rubric Viewer** is one of the four applications installed by this package. It is intended to be executed by all users (students or staff) to:
 - Display information about the portfolio configuration file provided by the Unit Convenor
 - Display the rubric settings and requirements to achieve each grade
 - Display grade calculation information

The application name is `portfolio_rubric`. Executing the command with the `-h` or `--help` parameters will print usage to the screen. The output is shown below.

```
$ portfolio_rubric -h
usage: portfolio_rubric [-h] [-V] portfolio_config

Portfolio Rubric Viewer - Graphical tool to view the Portfolio Rubric, rules, and calculation process. The configuration file is validated on startup. If valid, the configuration is displayed in a tabbed interface, otherwise the validation errors are displayed.

Portfolio configuration:
  portfolio_config  Path to the Portfolio TOML Configuration file

Extra functionality:
  -h, --help        Show this help message and exit
  -V, --version     show program's version number and exit

Part of the swinburne_portfolio_calculator package (v0.0.1)
```

Notes:
 - The Portfolio TOML Configuration file will be provided by the Unit Convenor and will typically be available for download on Canvas.

---

### Portfolio Calculator

Brief instructions follow, more detailed instructions at the Wiki: [Portfolio Calculator](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Portfolio-Calculator)

The **Portfolio Calculator** is one of the four applications installed by this package. It is intended to be executed by all users (students or staff) to:

 - Display current assessment grades
 - Calculate the current Portfolio Grade
 - Calculate a grade where all unsubmitted assessments either achieve the minimum passing grade or the maximum grade
 - Allow users to select grades for unsubmitted assessments to see the impact on the final grade

The application name is `portfolio_calculator`. Executing the command with the `-h` or `--help` parameters will print usage to the screen. The output is shown below.

```
$ portfolio_calculator -h
usage: portfolio_calculator [-s ID [ID ...]] [-c CLASS [CLASS ...]] [-h] [-v] [-V] portfolio_config canvasapi_config

Portfolio Explorer - Interactive NiceGUI tool to view current Portfolio results and explore possible outcomes for unsubmitted assessments When run by a staff member, all (filtered) students in the unit can be selected. When run by a student, only their own results are available.

Portfolio configuration:
  portfolio_config      Path to the Portfolio TOML Configuration file
  canvasapi_config      Path to the TOML Configuration file containing your Canvas API Token

Canvas:
  -s, --filter-students ID [ID ...]
                        Only select specified students
  -c, --filter-classes CLASS [CLASS ...]
                        Only select students where CLASS is part of the Section Name (NOTE: If --filter-students) is also specified will select students that meet both conditions

Extra functionality:
  -h, --help            Show this help message and exit
  -v, --verbose         Verbose mode. Causes portfolio_calculator to print debugging messages while running. Multiple -v options increase the verbosity. The maximum is 2.
  -V, --version         show program's version number and exit

Part of the swinburne_portfolio_calculator package (v0.0.1)
```

Notes:
 - The Portfolio TOML Configuration file will be provided by the Unit Convenor and will typically be available for download on Canvas.
 - The Canvas Token TOML Configuration is self-generated by the user.
 - The `-c` and `-s` options do nothing for student users

---

### Portfolio Configuration Validator

Brief instructions follow, more detailed instructions at the Wiki: [Portfolio Configuration Validator](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Portfolio-Configuration-Validator)

The **Portfolio Configuration Validator** is one of the four applications installed by this package. It is intended to be used by the **Unit Convenor** to
develop and test the Portfolio Rubric File prior to providing it to students and other staff.

This application is a more complex version and less user friendly version of the Portfolio Rubric Viewer. It is intended to be used to prepare and debug
problems in the Portfolio Rubric File. While students and other staff can use this application, it will **NOT** provide any more insightful information that the
other - more useful - programs provide.

The application name is `portfolio_chkconfig`. Executing the command with the `-h` or `--help` parameters will print usage to the screen. The output is shown below.

```
$ portfolio_chkconfig -h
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

Notes:
 - Should be used in conjunction with the instructions at the Wiki:[Portfolio Configuration Validator](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Portfolio-Configuration-Validator)

---

### Portfolio Resulting

Brief instructions follow, more detailed instructions at the Wiki: [Portfolio Resulting](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Portfolio-Resulting)

The **Portfolio Results Tool** is one of the four applications installed by this package. It is intended to be used by **Teaching Staff** to get final results and result details for all students in the Unit or within a nominated class. The program will download all assessments, calculate final Portfolio **Base** and **Bonus Marks**, and optionally:
 - Generate a spreadsheet with results
 - Upload calculated results back to Canvas

Students may use application however their access/functionality is limited to only create a spreadsheet with their own results.

The **Portfolio Calculator** is more useful in that it allows experimenting with the impact of different results for unsubmitted assessments. This tool only
calculates the final result.

The application name is `portfolio_results`. Executing the command with the `-h` or `--help` parameters will print usage to the screen. The output is shown below.

```bash
$ portfolio_results -h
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

Details on the format of the generated spreadsheet at the Wiki: [Portfolio Resulting](https://github.com/jason-but/swinburne-portfolio-calculator/wiki/Portfolio-Resulting)

#### Common Examples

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

---

## Future Work

This is not the final version of the program, edits still required:

1) Support for uploading calculated results back to Canvas
2) Student testing of the `portfolio_calculator` tool 
