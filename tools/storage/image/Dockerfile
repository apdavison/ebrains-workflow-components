FROM python:3.11.11-slim

# Install the pinned lock file (resolved from requirements.txt; see tools/relock.sh)
COPY requirements.txt.lock requirements.txt.lock
RUN pip install --no-cache-dir -r requirements.txt.lock

# copy python scripts, make executable and add to path
COPY bucket_push_file.py bucket_check_access.py download_url.py /home/tool/
RUN chmod +x /home/tool/bucket_push_file.py /home/tool/bucket_check_access.py /home/tool/download_url.py
ENV PATH="/home/tool:$PATH"

CMD [ "/bin/bash" ]
