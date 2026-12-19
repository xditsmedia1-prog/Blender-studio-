"""Lint a visual quality contract (JSON) before production and before each gate decision.

The contract format is documented in `templates/quality-contract.md`; a passing
example lives in `templates/quality-contract.example.json`.

What this checks: that the contract is complete and internally consistent --
references inspected, observable criteria, asset provenance, fidelity labels,
gate order, evidence and owners, temporal-review ownership, FX proof gates and
frame/duration arithmetic. What it does NOT check: whether any image, clip or
scene actually meets the criteria. A PASS here means "the contract can be used
to judge the work", never "the work is good".

Input schema: containers must have the documented JSON types (objects and
lists), otherwise the input is rejected with exit 2 instead of being linted.
Numbers must be finite and never booleans; criterion, gate, reference, asset
and FX ids must be unique. Evidence items, followup_owner and
temporal_review.reviewer must be strings (other types: exit 2); blank text is
not evidence or an owner, and a PASS gate needs at least one non-blank item.

Only the Python standard library is used.
Exit codes: 0 = PASS, 1 = FAIL (errors listed), 2 = unreadable or malformed input.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

FIDELITY = ('high', 'stylized', 'proxy_preview')
AXES = ('mass_scale', 'detail_macro', 'detail_meso', 'detail_micro', 'materials',
        'lighting', 'composition', 'atmosphere', 'motion', 'fx', 'delivery')
EVIDENCE = ('still_full', 'crop_1to1', 'clay', 'reference_side_by_side', 'turntable',
            'clip_realtime', 'frames_dense', 'probe', 'metadata', 'manifest')
STAGES = ('baseline_still', 'integration_still', 'motion_clip', 'fx_test', 'final')
STAGE_RANK = {'baseline_still': 0, 'integration_still': 1, 'motion_clip': 2, 'fx_test': 2, 'final': 3}
STATUSES = ('PENDING', 'PASS', 'REVISE', 'BLOCKED', 'NOT_OBSERVED')
ASSET_SOURCES = ('procedural', 'library', 'scan', 'generated', 'client', 'commissioned')
EXTERNAL_SOURCES = ('library', 'scan', 'generated', 'client', 'commissioned')
FX_CLASSES = ('fire', 'explosion', 'smoke', 'dust', 'rain', 'spray', 'splash', 'sparks',
              'debris', 'particles', 'speed', 'other')
FX_METHODS = ('simulation', 'artistic_approximation', 'hybrid')
TEMPORAL_STAGES = ('motion_clip', 'fx_test', 'final')
VAGUE = {'cinematic', 'premium', 'beautiful', 'stunning', 'aaa', 'photoreal', 'photorealistic',
         'realistic', 'nice', 'cool', 'epic', 'high', 'quality', 'good', 'great', 'better',
         'professional', 'pro', 'studio', 'level', 'look', 'looks', 'feel', 'vibe', 'polished',
         'detailed', 'rich', 'amazing', 'awesome', 'like', 'the', 'a', 'an', 'and', 'with',
         'very', 'more', 'should', 'must', 'be', 'is', 'it', 'of', 'to', 'in', 'film', 'movie'}
SHA256 = re.compile(r'^[0-9a-f]{64}$')


def _words(text):
    return re.findall(r"[a-z0-9]+", str(text).lower())


def _is_num(v):
    """Finite real number; booleans are not numbers here."""
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def _is_int(v):
    return not isinstance(v, bool) and isinstance(v, int)


def _type_error(where, expected, value):
    raise ValueError(f'{where} must be {expected}, got {type(value).__name__}')


def _check_structure(contract):
    """Container types are an input contract: reject them instead of crashing or linting nonsense."""
    if not isinstance(contract, dict):
        _type_error('contract', 'a JSON object', contract)
    if contract.get('deliverable') is not None and not isinstance(contract['deliverable'], dict):
        _type_error('deliverable', 'an object', contract['deliverable'])
    for key in ('references', 'criteria', 'assets', 'gates', 'fx'):
        items = contract.get(key)
        if items is None:
            continue
        if not isinstance(items, list):
            _type_error(key, 'a list of objects', items)
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                _type_error(f'{key}[{i}]', 'an object', item)
    for i, c in enumerate(contract.get('criteria') or []):
        for key in ('evidence', 'reference_ids'):
            if c.get(key) is not None and not isinstance(c[key], list):
                _type_error(f'criteria[{i}].{key}', 'a list', c[key])
    for i, g in enumerate(contract.get('gates') or []):
        for key in ('criteria', 'evidence'):
            if g.get(key) is not None and not isinstance(g[key], list):
                _type_error(f'gates[{i}].{key}', 'a list', g[key])
        if g.get('temporal_review') is not None and not isinstance(g['temporal_review'], dict):
            _type_error(f'gates[{i}].temporal_review', 'an object', g['temporal_review'])
    for i, fx in enumerate(contract.get('fx') or []):
        if fx.get('cache') is not None and not isinstance(fx['cache'], dict):
            _type_error(f'fx[{i}].cache', 'an object', fx['cache'])
    # Identifiers and enum-like fields are compared and used as keys: they must be strings.
    keys = {'references': ('id',), 'criteria': ('id', 'axis'), 'assets': ('id', 'source', 'fidelity',
            'replace_before_gate'), 'gates': ('id', 'stage', 'status'), 'fx': ('id', 'class', 'method',
            'still_proof_gate', 'microclip_gate')}
    for key, fields in keys.items():
        for i, item in enumerate(contract.get(key) or []):
            for field in fields:
                if item.get(field) is not None and not isinstance(item[field], str):
                    _type_error(f'{key}[{i}].{field}', 'a string', item[field])
    for key, sub in (('criteria', 'reference_ids'), ('gates', 'criteria'), ('criteria', 'evidence'),
                     ('gates', 'evidence')):
        for i, item in enumerate(contract.get(key) or []):
            for v in item.get(sub) or []:
                if not isinstance(v, str):
                    _type_error(f'{key}[{i}].{sub} items', 'strings', v)
    for i, g in enumerate(contract.get('gates') or []):
        tr = g.get('temporal_review') or {}
        for where, v in ((f'gates[{i}].followup_owner', g.get('followup_owner')),
                         (f'gates[{i}].temporal_review.reviewer', tr.get('reviewer'))):
            if v is not None and not isinstance(v, str):
                _type_error(where, 'a string', v)


def _filled(v):
    """A string with visible content (blank or whitespace-only text is not an owner or a proof)."""
    return isinstance(v, str) and bool(v.strip())


def lint(contract):
    errors, warnings = [], []

    def err(msg):
        errors.append(msg)

    def warn(msg):
        warnings.append(msg)

    _check_structure(contract)

    def unique(kind, items):
        ids = [x.get('id') for x in items]
        for dup in sorted({str(i) for i in ids if ids.count(i) > 1}):
            err(f'duplicate {kind} id {dup!r}: ids must be unique')

    fidelity = contract.get('fidelity')
    if fidelity not in FIDELITY:
        err(f'fidelity must be one of {FIDELITY}')

    # Deliverable arithmetic: frames, fps and duration must agree; no silent upscale.
    deliv = contract.get('deliverable') or {}
    kind = deliv.get('type')
    if kind not in ('still', 'clip', 'film'):
        err('deliverable.type must be still, clip or film')
    res = deliv.get('resolution')
    if not (isinstance(res, list) and len(res) == 2 and all(_is_int(v) and v > 0 for v in res)):
        err('deliverable.resolution must be [width, height] in pixels')
    rres = deliv.get('render_resolution', res)
    if 'render_resolution' in deliv and not (isinstance(rres, list) and len(rres) == 2
                                             and all(_is_int(v) and v > 0 for v in rres)):
        err('deliverable.render_resolution must be [width, height] in pixels')
    if res and rres and rres != res and not deliv.get('upscale_declared'):
        err('render_resolution differs from delivery resolution: declare the upscale '
            '(upscale_declared=true) or render at delivery size')
    if kind in ('clip', 'film'):
        fps, frames, dur = deliv.get('fps'), deliv.get('frames'), deliv.get('duration_s')
        if not (_is_num(fps) and fps > 0 and _is_int(frames) and frames > 0 and _is_num(dur) and dur > 0):
            err('clip/film deliverable needs positive fps, integer frames and duration_s')
        elif abs(fps * dur - frames) > 0.5:
            err(f'frames ({frames}) != fps x duration ({fps} x {dur} = {fps * dur:g})')

    # References must be inspected before they can define criteria.
    refs = contract.get('references') or []
    ref_ids = set()
    unique('reference', refs)
    if not refs and fidelity == 'high':
        err('high fidelity requires at least one reference (image, clip or written target)')
    for r in refs:
        rid = r.get('id')
        ref_ids.add(rid)
        if not rid or not r.get('source'):
            err('every reference needs id and source')
        if r.get('inspected') is not True:
            err(f'reference {rid!r} not inspected: look at it before turning it into criteria or code')
        if not r.get('purpose'):
            warn(f'reference {rid!r} has no purpose (what it is a reference FOR)')

    # Criteria: observable, evidence-backed, not adjectives.
    crits = contract.get('criteria') or []
    crit_ids, axes_seen = set(), set()
    unique('criterion', crits)
    if not crits:
        err('no criteria: write observable criteria before producing')
    for c in crits:
        cid = c.get('id')
        if not cid:
            err('every criterion needs an id')
        crit_ids.add(cid)
        if c.get('axis') not in AXES:
            err(f'criterion {cid!r}: axis must be one of {AXES}')
        else:
            axes_seen.add(c['axis'])
        content = [w for w in _words(c.get('observable', '')) if w not in VAGUE]
        if len(content) < 4:
            err(f'criterion {cid!r} is vague: name what is visible/measurable, where, at what size')
        ev = c.get('evidence') or []
        if not ev or any(e not in EVIDENCE for e in ev):
            err(f'criterion {cid!r}: evidence must be a non-empty list from {EVIDENCE}')
        for rid in c.get('reference_ids', []):
            if rid not in ref_ids:
                err(f'criterion {cid!r} cites unknown reference {rid!r}')
    if fidelity == 'high':
        for need in ('mass_scale', 'materials', 'lighting', 'composition'):
            if need not in axes_seen:
                err(f'high fidelity: no criterion on axis {need!r}')
        if len(axes_seen & {'detail_macro', 'detail_meso', 'detail_micro'}) < 2:
            err('high fidelity: criteria must cover at least two detail scales (macro/meso/micro)')

    # Assets: provenance for anything not built here; proxies must be labelled and replaced.
    assets = contract.get('assets') or []
    proxies = []
    unique('asset', assets)
    for a in assets:
        aid = a.get('id')
        if a.get('source') not in ASSET_SOURCES:
            err(f'asset {aid!r}: source must be one of {ASSET_SOURCES}')
        if a.get('source') in EXTERNAL_SOURCES:
            for key in ('license', 'provenance'):
                if not a.get(key):
                    err(f'asset {aid!r}: external asset needs {key}')
            if not SHA256.match(str(a.get('sha256', ''))):
                err(f'asset {aid!r}: external asset needs the sha256 of the file actually used')
            elif len(set(str(a['sha256']))) == 1:
                warn(f'asset {aid!r}: sha256 looks like a placeholder; hash the downloaded file')
        if a.get('fidelity') not in ('final', 'proxy'):
            err(f'asset {aid!r}: fidelity must be final or proxy')
        elif a['fidelity'] == 'proxy':
            proxies.append(a)
            if fidelity == 'high' and not a.get('replace_before_gate'):
                err(f'asset {aid!r}: proxy in a high-fidelity contract needs replace_before_gate')

    # Gates: known criteria, owner, evidence, order, temporal review ownership.
    gates = contract.get('gates') or []
    gate_ids = {g.get('id') for g in gates}
    unique('gate', gates)
    if not gates:
        err('no gates: define at least one review gate with its evidence')
    for g in gates:
        gid, stage, status = g.get('id'), g.get('stage'), g.get('status', 'PENDING')
        if not gid:
            err('every gate needs an id')
        if stage not in STAGES:
            err(f'gate {gid!r}: stage must be one of {STAGES}')
            continue
        if status not in STATUSES:
            err(f'gate {gid!r}: status must be one of {STATUSES}')
        if not g.get('owner'):
            err(f'gate {gid!r}: needs an owner who decides it')
        if not g.get('criteria'):
            err(f'gate {gid!r}: lists no criteria')
        for cid in g.get('criteria', []):
            if cid not in crit_ids:
                err(f'gate {gid!r} cites unknown criterion {cid!r}')
        evidence = g.get('evidence') or []
        if any(not _filled(e) for e in evidence):
            err(f'gate {gid!r}: evidence items must be non-blank paths')
        if status == 'PASS' and not any(_filled(e) for e in evidence):
            err(f'gate {gid!r}: PASS without evidence paths')
        if status == 'NOT_OBSERVED' and not _filled(g.get('followup_owner')):
            err(f'gate {gid!r}: NOT_OBSERVED needs followup_owner (who will observe it, when)')
        tr = g.get('temporal_review') or {}
        deferred = status == 'NOT_OBSERVED' and _filled(g.get('followup_owner'))
        if stage in TEMPORAL_STAGES and kind in ('clip', 'film'):
            if not _filled(tr.get('reviewer')) and not deferred:
                err(f'gate {gid!r}: temporal stage needs temporal_review.reviewer')
            if status == 'PASS' and tr.get('realtime_playback') is not True:
                err(f'gate {gid!r}: cannot PASS a temporal gate without real-time playback by its reviewer')
    for g in gates:
        stage = g.get('stage')
        if g.get('status') == 'PASS' and stage in STAGE_RANK:
            for earlier in gates:
                es = earlier.get('stage')
                if es in STAGE_RANK and STAGE_RANK[es] < STAGE_RANK[stage] and earlier.get('status') != 'PASS':
                    err(f'gate {g.get("id")!r} PASS while earlier gate {earlier.get("id")!r} is '
                        f'{earlier.get("status", "PENDING")}: approvals follow the ladder')
        if stage == 'final' and g.get('status') == 'PASS' and proxies:
            err(f'final gate {g.get("id")!r} PASS while proxy assets remain: '
                + ', '.join(str(p.get('id')) for p in proxies))
    for a in proxies:
        if a.get('replace_before_gate') and a['replace_before_gate'] not in gate_ids:
            err(f'asset {a.get("id")!r}: replace_before_gate {a["replace_before_gate"]!r} is not a gate')

    # FX: cause, forces, life cycle, scale, proof gates before budget.
    unique('fx', contract.get('fx') or [])
    for fx in contract.get('fx') or []:
        fid = fx.get('id')
        if fx.get('class') not in FX_CLASSES:
            err(f'fx {fid!r}: class must be one of {FX_CLASSES}')
        if fx.get('method') not in FX_METHODS:
            err(f'fx {fid!r}: method must be one of {FX_METHODS}')
        for key in ('story_cause', 'source', 'forces', 'birth', 'motion', 'dissipation',
                    'scale_m', 'interactions'):
            if fx.get(key) in (None, '', []):
                err(f'fx {fid!r}: missing {key}')
        for key in ('still_proof_gate', 'microclip_gate'):
            if fx.get(key) not in gate_ids:
                err(f'fx {fid!r}: {key} must name an existing gate')
        if fx.get('method') in ('simulation', 'hybrid'):
            cache = fx.get('cache') or {}
            if not cache.get('path') or cache.get('deterministic') is not True:
                err(f'fx {fid!r}: simulation needs cache.path and cache.deterministic=true (seed, frame range)')
        if fx.get('method') == 'artistic_approximation' and not fx.get('why_not_simulated'):
            err(f'fx {fid!r}: artistic approximation needs why_not_simulated')

    if not contract.get('stop_points'):
        warn('no stop_points: say where work pauses for client approval')
    return {'status': 'FAIL' if errors else 'PASS', 'errors': errors, 'warnings': warnings,
            'scope': 'contract completeness and consistency only; not image or motion quality'}


def _reject_constant(name):
    raise ValueError(f'non-finite JSON number {name} is not accepted')


def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or '').splitlines()[0])
    ap.add_argument('contract', type=Path)
    args = ap.parse_args(argv)
    try:
        data = json.loads(args.contract.read_text(encoding='utf-8-sig'), parse_constant=_reject_constant)
        result = lint(data)
    except (OSError, ValueError) as exc:
        print(json.dumps({'status': 'ERROR', 'error': str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
