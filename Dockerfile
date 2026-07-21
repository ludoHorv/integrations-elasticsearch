FROM hub.dataloop.ai/dtlpy-runner-images/cpu:python3.10_opencv

# Install required packages explicitly
RUN pip install --no-cache-dir \
    dtlpy \
    elasticsearch \
    fastapi \
    uvicorn[standard] \
    aiofiles \
    pydantic \
    typing-extensions
