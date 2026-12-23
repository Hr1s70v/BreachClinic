FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

# The estate's reachability probe. `python:3.12-slim` does not carry it, and
# level 5's diagnostics console runs it — see `levels/05-cmdi/routes.py`, and
# ROADMAP.md, where the image change the console needs is written down as part of
# the level rather than as a detail of it. The console is the reason this line
# exists; nothing else in the lab runs a program from the image.
RUN apt-get update \
 && apt-get install --no-install-recommends --yes iputils-ping \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /lab

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["python", "run.py"]
