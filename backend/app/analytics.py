"""Read-only aggregates over persisted jobs. No prompts or filesystem paths are returned."""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta, timezone
import math
from statistics import mean, median
from zoneinfo import ZoneInfo

ZONE = ZoneInfo('Europe/Bucharest')
CREATIVE = {'generation', 'editing', 'video', 'upscale', 'background', 'prompt'}
ACTIVE = {'queued', 'running', 'cancelling'}


def stamp(value):
    try:
        date = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return date.replace(tzinfo=timezone.utc) if date.tzinfo is None else date
    except (ValueError, TypeError, AttributeError):
        return None


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def elapsed(job):
    measured = number((job.get('metrics') or {}).get('processing_seconds'))
    if measured is not None and measured >= 0:
        return measured
    if failure(job) == 'Interrupted':
        return None  # A restart timestamp includes downtime, not measured processing.
    start, end = stamp(job.get('started_at')), stamp(job.get('completed_at'))
    return max(0, (end-start).total_seconds()) if start and end else None


def model_id(job):
    payload = job.get('payload') or {}
    return (payload.get('model_id') if job.get('type') == 'install' else
            payload.get('variant', 'birefnet') if job.get('type') == 'background' else payload.get('model')) or 'other'


def failure(job):
    message = (job.get('error') or '').lower()
    if any(text in message for text in ('out of memory', 'outofmemory', 'cuda error: memory')): return 'Out of memory'
    if any(text in message for text in ('checksum', 'download', 'httpstatus', 'network')): return 'Download or network'
    if any(text in message for text in ('missing', 'not found', 'no such file', 'not installed')): return 'Missing model or file'
    if any(text in message for text in ('shutdown', 'application stopped', 'interrupted')): return 'Interrupted'
    return 'Other error'


def rollup(jobs):
    completed = [job for job in jobs if job.get('status') == 'completed']
    failed = sum(job.get('status') == 'failed' for job in jobs)
    times = sorted(time for job in completed if (time := elapsed(job)) is not None)
    waits = []
    for job in jobs:
        created, started = stamp(job.get('created_at')), stamp(job.get('started_at'))
        if created and started: waits.append(max(0, (started-created).total_seconds()))
    return dict(jobs=len(jobs), completed=len(completed), failed=failed,
                cancelled=sum(job.get('status') == 'cancelled' for job in jobs),
                active=sum(job.get('status') in ACTIVE for job in jobs),
                success_rate=round(len(completed)/(len(completed)+failed)*100, 1) if completed or failed else None,
                timed_jobs=len(times), average_seconds=round(mean(times), 3) if times else None,
                median_seconds=round(median(times), 3) if times else None,
                p95_seconds=round(times[max(0, math.ceil(len(times)*.95)-1)], 3) if times else None,
                total_seconds=round(sum(times), 3), average_wait=round(mean(waits), 3) if waits else None)


def paginate(items, page=1, page_size=20):
    total = len(items)
    pages = max(1, math.ceil(total/page_size))
    page = min(max(1, page), pages)
    offset = (page-1)*page_size
    return items[offset:offset+page_size], dict(page=page, page_size=page_size, total=total, total_pages=pages,
                                               start=offset+1 if total else 0, end=min(offset+page_size, total))


def build_report(jobs, events=(), *, period='7', model='all', local=True, current=None, catalog=None, pages=None, page_sizes=None):
    pages, page_sizes = pages or {}, page_sizes or {}
    pagination = {}
    def table(key, items):
        rows, pagination[key] = paginate(items, pages.get(key, 1), page_sizes.get(key, 20))
        return rows
    current = current or datetime.now(timezone.utc)
    today = current.astimezone(ZONE).date()
    start = None if period == 'all' else datetime.combine(today-timedelta(days=int(period)-1), time.min, tzinfo=ZONE)
    records = [job for job in [*jobs, *events] if not job.get('trashed_at')
               and job.get('type') in CREATIVE | {'install'} and model_id(job) != 'diagnostic'
               and (date := stamp(job.get('created_at'))) and date <= current and (start is None or date >= start)]
    available = sorted({model_id(job) for job in records if local or job.get('type') != 'install'})
    records = [job for job in records if model == 'all' or model_id(job) == model]
    creative = [job for job in records if job.get('type') in CREATIVE]
    complete = [job for job in creative if job.get('status') == 'completed']
    catalog = catalog or {}
    names = {'birefnet': 'BiRefNet', 'birefnet-hr': 'BiRefNet HR', 'birefnet-matting': 'BiRefNet Matting', 'sdxl': 'SDXL'}
    name = lambda id: catalog.get(id, {}).get('name', names.get(id, id))
    summary = rollup(creative)
    summary.update({kind: sum(job.get('type') == kind for job in complete) for kind in CREATIVE})
    summary.update(reference_jobs=sum(bool((job.get('payload') or {}).get('reference_ids')) for job in creative),
                   masked_jobs=sum(bool((job.get('payload') or {}).get('mask_id')) for job in creative))
    grouped = defaultdict(list)
    for job in creative: grouped[model_id(job)].append(job)
    by_model = []
    for id, items in grouped.items():
        row = dict(id=id, name=name(id), precision=catalog.get(id, {}).get('precision'), **rollup(items))
        if local:
            peaks = [peak for job in items if (peak := number((job.get('metrics') or {}).get('peak_vram_mb'))) is not None and peak > 0]
            row['peak_vram_mb'] = max(peaks) if peaks else None
        by_model.append(row)
    chart_days = 30 if period in {'30', 'all'} else 7
    daily = {str(today-timedelta(days=index)): dict(completed=0, failed=0, cancelled=0) for index in reversed(range(chart_days))}
    for job in creative:
        key = str(stamp(job['created_at']).astimezone(ZONE).date())
        if key in daily and job.get('status') in daily[key]: daily[key][job['status']] += 1
    configs = defaultdict(list)
    seeds = Counter()
    for job in creative:
        payload = job.get('payload') or {}
        if job.get('type') in {'generation', 'editing'}:
            configs[(model_id(job), payload.get('steps'), payload.get('guidance'), payload.get('width'), payload.get('height'))].append(job)
        seed = payload.get('seed')
        if job.get('status') == 'completed' and number(seed) is not None and seed >= 0:
            seeds[(model_id(job), seed)] += 1
    configurations = [dict(model=id, name=name(id), steps=steps, guidance=guidance, width=width, height=height,
                           guidance_used=id not in {'qwen21', 'flux3-klein', 'flux2-klein-4b', 'z-image-turbo'}, **rollup(items))
                      for (id, steps, guidance, width, height), items in configs.items()]
    recent = []
    activity = sorted(creative, key=lambda job: (stamp(job['created_at']), job['id']), reverse=True)
    for job in table('recent', activity):
        payload = job.get('payload') or {}
        recent.append(dict(id=job['id'], created_at=job['created_at'], model=model_id(job), name=name(model_id(job)),
                           type=job['type'], status=job.get('status'), seconds=elapsed(job),
                           settings={key: payload[key] for key in ('steps', 'guidance', 'seed', 'width', 'height', 'duration', 'fps', 'factor') if number(payload.get(key)) is not None},
                           error=failure(job) if job.get('status') == 'failed' else None))
    report = dict(version=2, period=period, model=model, generated_at=current.isoformat(), timezone='Europe/Bucharest',
                  source='Full saved history; excludes Trash and CPU diagnostics',
                  available_models=[dict(id=id, name=name(id)) for id in available], summary=summary,
                  models=table('models', sorted(by_model, key=lambda row: (-row['jobs'], row['id']))),
                  daily=[dict(date=key, **value) for key, value in daily.items()],
                  configurations=table('configurations', sorted(configurations, key=lambda row: (-row['jobs'], row['model'],
                      row['steps'] if row['steps'] is not None else -1, row['guidance'] if row['guidance'] is not None else -1,
                      row['width'] if row['width'] is not None else -1, row['height'] if row['height'] is not None else -1))),
                  seeds=dict(recorded=sum(seeds.values()), unique=len(seeds), repeated=sum(count-1 for count in seeds.values()),
                             most_used=[dict(model=id, name=name(id), seed=seed, count=count) for (id, seed), count in seeds.most_common(8)]),
                  failures=[dict(reason=key, count=value) for key, value in Counter(failure(job) for job in creative if job.get('status') == 'failed').most_common()],
                  recent=recent, pagination=pagination)
    if local:
        downloads = [job for job in records if job.get('type') == 'install']
        network = [value for job in downloads if (value := number((job.get('result') or {}).get('network_bytes', (job.get('metrics') or {}).get('network_bytes')))) is not None]
        report['downloads'] = dict(**rollup(downloads), network_bytes=sum(network), measured_attempts=len(network),
                                  legacy_attempts=len(downloads)-len(network),
                                  reused_components=sum((job.get('result') or {}).get('reused_components', 0) for job in downloads),
                                  recent=[dict(id=job['id'], name=name(model_id(job)), status=job.get('status'),
                                               created_at=job.get('created_at'), bytes=(job.get('result') or {}).get('network_bytes', (job.get('metrics') or {}).get('network_bytes')))
                                          for job in table('downloads', sorted(downloads, key=lambda item: (stamp(item['created_at']), item['id']), reverse=True))])
    return report
