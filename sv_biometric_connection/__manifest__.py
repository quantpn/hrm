# -*- coding: utf-8 -*-
{
    "name": "Biometric Device Integration",
    "version": "19.0.1.0.0",
    "category": "Human Resources",
    "summary": "Integrating Biometric Device  With HR",
    "description": "This module integrates Odoo with the biometric"
    "device,odoo18,odoo,hr,attendance",
    "author": "VDX",
    "company": "VDX",
    "maintainer": "VDX",
    "website": "https://vdx.vn/",
    "depends": [
        "base_setup",
        "queue_job",
        "mail",
        "hr",
        "sv_hr_attendance",
    ],
    "external_dependencies": {
        "python": ["pyzk"],
    },
    "data": [
        "security/ir.model.access.csv",
        "data/cron_download.xml",
        "views/biometric_device_details_views.xml",
        "views/hr_employee_views.xml",
        "views/zk_machine_attendance.xml",
        "views/ir_logging.xml",
        "wizards/pull_all_attendance.xml",
        "views/biometric_device_attendance_menus.xml",
    ],
    "license": "AGPL-3",
    "installable": True,
    "auto_install": False,
    "application": False,
}
