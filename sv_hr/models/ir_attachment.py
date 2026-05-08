# -*- coding: utf-8 -*-
# pylint: disable=super-with-arguments
import logging
import os
import werkzeug
from odoo import models
from odoo.http import Stream, root, request
from odoo.tools import config, SQL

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

    def init(self):
        try:
            super().init()
        except Exception:  # pylint: disable=broad-except
            self.env.cr.rollback()
            try:
                self.env.cr.execute("CREATE EXTENSION IF NOT EXISTS unaccent;")
                self.env.cr.execute("""
                    CREATE OR REPLACE FUNCTION public.unaccent(text)
                    RETURNS text AS '$libdir/unaccent', 'unaccent_dict'
                    LANGUAGE c IMMUTABLE STRICT;
                """)
                super().init()
            except Exception:  # pylint: disable=broad-except
                self.env.cr.rollback()
                if self.env.registry.has_trigram:
                    query = SQL('''
                        CREATE INDEX IF NOT EXISTS ir_attachment_index_content_applicant_trgm_idx
                        ON ir_attachment USING gin (index_content gin_trgm_ops)
                        WHERE res_model = 'hr.applicant'
                    ''')
                    self.env.cr.execute(query)
