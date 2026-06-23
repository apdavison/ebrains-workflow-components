FROM python:3.11

WORKDIR /usr/src/app

COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt
RUN pip install cwltool

COPY merge_blocks_cli.py merge_blocks_cli.py
RUN chmod +x merge_blocks_cli.py

ENV PATH="/usr/src/app:$PATH"

CMD [ "/bin/sh" ]
