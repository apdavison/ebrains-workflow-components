FROM python:3.14-alpine

WORKDIR /usr/src/app

RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir click requests fairgraph==0.13.6

COPY download_KG_datafile.py download_KG_datafile.py
RUN chmod +x download_KG_datafile.py

ENV PATH="/usr/src/app:$PATH"

CMD [ "/bin/sh" ]
