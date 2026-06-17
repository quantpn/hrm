import json
import re
from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class BlogPost(models.Model):
    _inherit = "blog.post"

    app_content = fields.Html(
        string="App Content (Mobile)",
        compute="_compute_app_content",
        store=True,
        translate=True,
        sanitize=False,
    )

    @api.depends("content")
    def _compute_app_content(self):
        """Tính toán nội dung đa ngôn ngữ và chuyển đổi URL ảnh sang tuyệt đối."""
        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url") or ""
        )
        if base_url.endswith("/"):
            base_url = base_url[:-1]
        for post in self:
            content_data = post.content
            if isinstance(content_data, (str, fields.Markup)):
                lang = self.env.context.get("lang") or "vi_VN"
                content_data = {lang: str(content_data)}
            elif not isinstance(content_data, dict):
                content_data = {}
            new_app_content = {}
            for lang, html_content in content_data.items():
                if html_content:
                    html_str = str(html_content)
                    if "/web/image/" in html_str:
                        html_str = html_str.replace('src="/', f'src="{base_url}/')
                        html_str = html_str.replace('href="/', f'href="{base_url}/')
                        html_str = html_str.replace(
                            'data-original-src="/', f'data-original-src="{base_url}/'
                        )
                    new_app_content[lang] = html_str
                else:
                    new_app_content[lang] = False
            # post.app_content = new_app_content
            post.update_field_translations("app_content", new_app_content)

    @api.model
    def get_blog_posts_api(self, **kwargs):
        """API trả về danh sách bài đăng cho Mobile App"""
        limit = int(kwargs.get("limit", 10))
        offset = int(kwargs.get("offset", 0))
        lang = self._context.get("lang") or "vi_VN"

        domain = [("is_published", "=", True)]
        posts = (
            self.sudo()
            .with_context(lang=lang)
            .search(domain, limit=limit, offset=offset, order="published_date desc")
        )

        base_url = (
            self.env["ir.config_parameter"].sudo().get_param("web.base.url") or ""
        )
        result = []
        for post in posts:
            try:
                name_json = post.name
                if isinstance(name_json, str):
                    name_json = json.loads(name_json)
                title = name_json.get(lang) or name_json.get("en_US") or ""
            except:
                title = ""
            cover_url = ""
            try:
                cover_data = post.cover_properties
                if isinstance(cover_data, str):
                    cover_data = json.loads(cover_data)
                # Odoo 18 lưu CSS trong background-image
                bg_img = cover_data.get("background-image", "")
                url_match = re.search(r"url\((.*?)\)", bg_img)
                if url_match:
                    cover_url = url_match.group(1).strip("'\"")
                    if cover_url.startswith("/"):
                        cover_url = base_url + cover_url
            except:
                pass

            result.append(
                {
                    "id": post.id,
                    "title": title,
                    "published_date": post.published_date.strftime("%Y-%m-%d %H:%M:%S")
                    if post.published_date
                    else "",
                    "cover_image_url": cover_url,
                    "app_content": post.app_content,
                }
            )

        return {
            "status": "success",
            "total_records": self.search_count(domain),
            "data": result,
        }
