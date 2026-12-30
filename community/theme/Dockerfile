FROM cvat/ui:v2.87.0@sha256:652f1d9a037107e0b2cb44de1ace08fa3cac11968cc1fc43fad73463ee190cae
USER root
COPY theme/theme.css theme/theme.js theme/annotriqo.svg /usr/share/nginx/html/annotriqo/
COPY CVAT-LICENSE.txt /usr/share/nginx/html/annotriqo/CVAT-LICENSE.txt
COPY theme/patch-index.sh /tmp/annotriqo-patch-index.sh
RUN sh /tmp/annotriqo-patch-index.sh /usr/share/nginx/html/index.html && rm /tmp/annotriqo-patch-index.sh
USER 101
