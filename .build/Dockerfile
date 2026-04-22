FROM ghcr.io/vdx-vn/odoo:18

RUN apt-get update && apt-get install -y locales && \
    locale-gen en_US.UTF-8

ENV LANG en_US.UTF-8
ENV LANGUAGE en_US:en
ENV LC_ALL en_US.UTF-8

RUN update-locale LANG=en_US.UTF-8 LANGUAGE=en_US:en LC_ALL=en_US.UTF-8

COPY ./requirements.txt /etc/odoo/requirements.txt
RUN pip3 install --break-system-packages --ignore-installed -r /etc/odoo/requirements.txt
