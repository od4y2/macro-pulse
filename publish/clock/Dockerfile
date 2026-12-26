FROM public.ecr.aws/docker/library/python:3.13-slim-bookworm
WORKDIR /clock
COPY tick.py .
USER 65534:65534
CMD ["python", "-I", "-B", "/clock/tick.py"]
