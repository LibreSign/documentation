# SPDX-FileCopyrightText: 2026 LibreCode coop and contributors
# SPDX-License-Identifier: CC-BY-3.0

import os
import sys
import datetime
sys.path.insert(0, os.path.abspath('../'))
from conf import *

html_context = {**html_context, 'conf_py_path': '/developer_manual/'}
