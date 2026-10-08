FROM python:3.14.6-alpine

WORKDIR /usr/src/app

# Install the pinned lock file (resolved from requirements.txt; see tools/relock.sh)
COPY requirements.txt.lock requirements.txt.lock
RUN pip install --no-cache-dir -r requirements.txt.lock

COPY download_KG_datafile.py download_KG_datafile.py
RUN chmod +x download_KG_datafile.py

ENV PATH="/usr/src/app:$PATH"

CMD [ "/bin/sh" ]
