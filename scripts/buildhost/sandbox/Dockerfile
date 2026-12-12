# Scoring image: upstream ganler/evalplus (pinned by digest) made runnable as a non-root user with a
# read-only root filesystem and no network. Dataset and ground-truth outputs are baked in at build time.
FROM ganler/evalplus@sha256:26b118098bef281fe8dfe999bf05f1d5b45374b4e6c00161ec0f30592aef4740

RUN mkdir -p /opt/cache \
 && cp -r /root/.cache/evalplus /opt/cache/evalplus \
 && XDG_CACHE_HOME=/opt/cache python -c "\
from evalplus.data import get_human_eval_plus, get_human_eval_plus_hash; \
from evalplus.evaluate import get_groundtruth; \
get_groundtruth(get_human_eval_plus(), get_human_eval_plus_hash(), [])" \
 && chmod -R a+rX /opt/cache \
 && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin scorer

USER 10001:10001
ENV XDG_CACHE_HOME=/opt/cache HOME=/tmp PYTHONDONTWRITEBYTECODE=1
WORKDIR /tmp
