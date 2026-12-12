FROM python:3.11.11

WORKDIR /usr/src/app

# Install the pinned lock file (resolved from requirements.txt; see
# tools/relock.sh)
COPY requirements.txt.lock requirements.txt.lock
RUN pip install --no-cache-dir -r requirements.txt.lock

# Install the Cobrawap release without its dependencies, such that Snakemake is
# not installed, and remove the command that runs pipeline stages
RUN pip install --no-cache-dir --no-deps cobrawap==0.2.3 && \
    rm "$(command -v cobrawap)"

# Provide the logger that the block scripts import from Snakemake
COPY snakemake /tmp/snakemake
RUN SITE="$(python -c 'import site; print(site.getsitepackages()[0])')" && \
    mv /tmp/snakemake "$SITE/snakemake" && \
    echo "$SITE/cobrawap/pipeline" > "$SITE/cobrawap_pipeline.pth"

# Do not import modules from the working directory of the job
ENV PYTHONSAFEPATH=1

CMD [ "/bin/sh" ]
