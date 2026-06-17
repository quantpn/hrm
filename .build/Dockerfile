FROM ghcr.io/vdx-vn/odoo-ent:19

RUN apt-get update && apt-get install -y locales && \
    locale-gen en_US.UTF-8

ENV LANG=en_US.UTF-8
ENV LANGUAGE=en_US:en
ENV LC_ALL=en_US.UTF-8

RUN update-locale LANG=en_US.UTF-8 LANGUAGE=en_US:en LC_ALL=en_US.UTF-8

#RUN mkdir -p /usr/share/fonts/truetype/times-new-roman
#COPY ./fonts/times-new-roman.ttf /usr/share/fonts/truetype/times-new-roman/
#RUN fc-cache -f -v

COPY ./requirements.txt /etc/odoo/requirements.txt

RUN pip3 install -r /etc/odoo/requirements.txt --break-system-packages
RUN apt-get update && apt-get --no-install-recommends install libreoffice -y