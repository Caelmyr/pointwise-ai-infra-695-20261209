FROM python:3.11-slim
WORKDIR /bench
COPY . .
ENTRYPOINT ["python", "-B", "-m", "aperture_ratio"]
CMD ["--archive", "/archive/shift.sqlite"]
