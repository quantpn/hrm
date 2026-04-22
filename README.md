# Odoo Project Template

## About

`odoo-project-template` is a custom Odoo project for the Odoo platform developed by VDX.

Main functions in this repository:
- Template for Odoo project development

Odoo version:
- `18.0`

## Instructions

### Add Python libraries

If the project needs additional Python libraries, add them to:
- [`.build/requirements.txt`](./.build/requirements.txt)

### Skip CI checks or auto install

If you need to skip some automated checks or auto installation, define the related repository variable and contact the repository owner for approval.

Supported variables:
- `IGNORE_LINTERS`: skip lint checks
- `IGNORE_TEST`: skip unit test checks
- `IGNORED_AUTO_INSTALL`: skip automatic module installation

