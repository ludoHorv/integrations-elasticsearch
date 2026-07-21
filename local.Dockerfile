FROM hub.dataloop.ai/dtlpy-runner-images/cpu:python3.10_opencv

USER root

# Install required packages
RUN apt-get update && apt-get install -y \
    curl \
    nginx && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Dell proxy intercepts TLS — trust Dell CAs system-wide and always use the internal PyPI mirror
COPY certs/dellca2018-bundle.crt /usr/local/share/ca-certificates/
RUN update-ca-certificates
ENV PIP_CERT=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt \
    PIP_INDEX_URL=https://artifacts.dell.com/artifactory/api/pypi/python-remote/simple

# Install Node.js and npm (download script to file before executing to avoid pipe-to-shell)
RUN curl -fsSL https://deb.nodesource.com/setup_20.x -o /tmp/nodesource_setup.sh && \
    bash /tmp/nodesource_setup.sh && \
    rm -f /tmp/nodesource_setup.sh && \
    apt-get install -y nodejs

# Generate SSL certificate
RUN openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout /etc/ssl/private/local.dataloop.ai.key \
    -out /etc/ssl/certs/local.dataloop.ai.crt \
    -subj "/CN=local.dataloop.ai"

WORKDIR /tmp/app

RUN pip install --no-cache-dir \
    dtlpy \
    elasticsearch \
    fastapi \
    uvicorn[standard] \
    aiofiles \
    pydantic \
    typing-extensions

# Set the default command to run start_dev.sh (available via volume mount)
CMD ["bash", "-c", "chmod +x /tmp/app/start_dev.sh && ./start_dev.sh"]
