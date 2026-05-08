# -*- coding: utf-8 -*-
# pylint: disable=super-with-arguments
import logging
import os

import werkzeug

from odoo import models
from odoo.http import Stream, root, request
from odoo.tools import config

_logger = logging.getLogger(__name__)


class IrAttachment(models.Model):
    _inherit = 'ir.attachment'

    def _to_http_stream_with_db(self, db_name, default_mimetype='image/jpeg'):
        """ Clone _to_http_stream method and adding db_name param """
        self.ensure_one()

        stream = Stream(
            mimetype=self.mimetype or default_mimetype,
            download_name=self.name,
            etag=self.checksum,
            public=self.public,
        )

        if self.store_fname:
            stream.type = 'path'
            stream.path = werkzeug.security.safe_join(
                os.path.abspath(config.filestore(db_name)),
                self.store_fname
            )

            stat = os.stat(stream.path)
            stream.last_modified = stat.st_mtime
            stream.size = stat.st_size

        elif self.db_datas:
            stream.type = 'data'
            stream.data = self.raw
            stream.last_modified = self.write_date
            stream.size = len(stream.data)

        elif self.url:
            # When the URL targets a file located in an addon, assume it
            # is a path to the resource. It saves an indirection and
            # stream the file right away.
            static_path = root.get_static_file(
                self.url,
                host=request.httprequest.environ.get('HTTP_HOST', '')
            )
            if static_path:
                stream = Stream.from_path(static_path, public=True)
            else:
                stream.type = 'url'
                stream.url = self.url

        else:
            stream.type = 'data'
            stream.data = b''
            stream.size = 0

        return stream

    def fetch(self, field_names):
        try:
            return super().fetch(field_names)
        except Exception:
            return super(IrAttachment, self.sudo()).fetch(field_names)
