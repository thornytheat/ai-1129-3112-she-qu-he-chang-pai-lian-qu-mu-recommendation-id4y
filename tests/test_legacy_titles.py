from copy import deepcopy
from datetime import timedelta

import pytest

from choirfolio.flow import run_search
from choirfolio.settings import alias_records, case_records, source_records
from choirfolio.legacy_titles.registry import build_alias_register
from choirfolio.legacy_titles.resolution import extract_mentions, resolve_mentions
from choirfolio.legacy_titles.service import ConfirmationBook, canonical_request, confirm_resolution
from choirfolio.rehearsal_brief.service import parse
from choirfolio.score_library.service import snapshot


def base_request(text, **overrides):
    body = deepcopy(case_records()[0]['request'])
    body['text'] = text
    body.update(overrides)
    return body


def register_at(moment):
    return build_alias_register(alias_records(), moment)


def chain(body, book=None):
    return run_search(body, source_records(), alias_records(),
                      ConfirmationBook() if book is None else book)


def statuses(receipt):
    return {item['alias']: item['status'] for item in receipt['legacy_titles']['mentions']}


def test_late_registration_hidden_until_published():
    # TRAP-54：未来发布的旧名登记不得污染当前认名
    body = base_request('船工老号子 北山工坊')
    receipt = chain(body).receipt()
    assert receipt['legacy_titles']['mentions'] == []
    later = base_request('船工老号子 北山工坊', as_of='2026-11-30T12:00:00+08:00')
    receipt_later = chain(later).receipt()
    assert receipt_later['legacy_titles']['resolved_ids'] == ['H-21']


def test_effective_window_is_half_open():
    # TRAP-57：生效窗口端点不双算
    moment = parse(base_request('x', as_of='2026-11-20T08:00:00+08:00')).as_of
    assert register_at(moment).lookup('午前旧名') == ()
    assert register_at(moment - timedelta(seconds=1)).lookup('午前旧名')


def test_withdrawn_alias_does_not_reactivate_old_revision():
    receipt = chain(base_request('练声短句 社区编曲')).receipt()
    assert receipt['legacy_titles']['mentions'] == []
    assert {'alias_id': 'A-4', 'reason': '已停用'} in receipt['legacy_titles']['register']['isolated']


def test_collision_never_auto_picks_by_singability():
    # TRAP-55：撞名时即使只有一张谱能唱，也不得自动认领
    body = base_request('河岸旧调')
    receipt = chain(body).receipt()
    mention = receipt['legacy_titles']['mentions'][0]
    assert mention['status'] == '旧名撞名'
    assert mention['candidate_ids'] == ['H-18', 'H-3']
    assert mention['score_id'] is None
    assert receipt['legacy_titles']['resolved_ids'] == []


def test_provenance_disambiguates_collision():
    body = base_request('河岸旧调 北山工坊')
    receipt = chain(body).receipt()
    mention = receipt['legacy_titles']['mentions'][0]
    assert mention['status'] == '旧名认谱'
    assert mention['score_id'] == 'H-18'
    assert receipt['legacy_titles']['resolved_ids'] == ['H-18']


def test_wrong_provenance_is_flagged_not_guessed():
    body = base_request('河岸旧调 社区编曲')
    receipt = chain(body).receipt()
    mention = receipt['legacy_titles']['mentions'][0]
    assert mention['status'] == '出处不符'
    assert set(mention['detail']['登记出处']) == {'北山工坊', '冬日手稿'}
    assert receipt['legacy_titles']['resolved_ids'] == []


def test_interleaved_sheet_resolves_what_it_can():
    # TRAP-56：同一张单交错写多个旧名和出处，认得准的照常推荐
    body = base_request('灯盏小调 冬日手稿 河岸旧调')
    receipt = chain(body).receipt()
    by_alias = {item['alias']: item for item in receipt['legacy_titles']['mentions']}
    assert by_alias['灯盏小调']['status'] == '旧名认谱'
    assert by_alias['灯盏小调']['score_id'] == 'H-16'
    assert by_alias['河岸旧调']['status'] == '旧名撞名'
    assert receipt['legacy_titles']['resolved_ids'] == ['H-16']


def test_provenance_uses_nearest_occurrence():
    body = base_request('冬日手稿 河岸旧调 北山工坊')
    receipt = chain(body).receipt()
    mention = next(item for item in receipt['legacy_titles']['mentions']
                   if item['alias'] == '河岸旧调')
    assert mention['provenance'] == '北山工坊'


def test_resolved_score_joins_ranking_but_still_passes_hard_rules():
    body = base_request('河岸旧调 北山工坊')
    flow = chain(body)
    assert flow.recall.channels['legacy'] == ('H-18',)
    assert flow.recall.results[0].key == 'H-18'
    receipt = flow.receipt()
    rejected = next(item for item in receipt['rejections'] if item['id'] == 'H-18')
    assert '排练时长超限' in rejected['reasons']
    assert 'H-18' not in receipt['audit']['selection_order']


def test_target_score_not_visible_is_reported():
    body = base_request('曙光旧名 社区编曲')
    future = base_request(body['text'], as_of='2026-11-20T07:59:00+08:00')
    receipt = chain(future).receipt()
    mention = receipt['legacy_titles']['mentions'][0]
    assert mention['status'] == '目标谱面未生效'
    assert mention['candidate_ids'] == ['H-10']
    assert receipt['legacy_titles']['resolved_ids'] == []


def test_confirmation_pins_retry_on_same_sheet():
    # TRAP-58：指挥确认的谱在原单重试时不改换
    body = base_request('河岸旧调')
    book = ConfirmationBook()
    ticket = parse(body)
    view = snapshot(source_records(), ticket.as_of)
    sheet_id = confirm_resolution(ticket, view, alias_records(), book, '河岸旧调', None, 'H-3')
    first = chain(body, book).receipt()
    second = chain(body, book).receipt()
    assert first['legacy_titles']['sheet_id'] == sheet_id
    assert first['legacy_titles']['mentions'][0]['status'] == '确认沿用'
    assert first['legacy_titles']['resolved_ids'] == ['H-3']
    assert first['audit']['rehearsal_list_id'] == second['audit']['rehearsal_list_id']
    assert first['audit']['selection_order'][0] == 'H-3'


def test_new_sheet_reopens_resolution():
    body = base_request('河岸旧调')
    book = ConfirmationBook()
    ticket = parse(body)
    view = snapshot(source_records(), ticket.as_of)
    confirm_resolution(ticket, view, alias_records(), book, '河岸旧调', None, 'H-3')
    other = base_request('河岸旧调 民谣')
    receipt = chain(other, book).receipt()
    assert receipt['legacy_titles']['sheet_id'] != canonical_request(ticket)
    assert receipt['legacy_titles']['pinned'] == []
    assert receipt['legacy_titles']['mentions'][0]['status'] == '旧名撞名'


def test_confirmation_rejects_score_outside_candidates():
    body = base_request('河岸旧调')
    ticket = parse(body)
    view = snapshot(source_records(), ticket.as_of)
    with pytest.raises(ValueError, match='候选集合'):
        confirm_resolution(ticket, view, alias_records(), ConfirmationBook(),
                           '河岸旧调', None, 'H-99')


def test_confirmation_for_absent_mention_is_rejected():
    body = base_request('灯盏小调 冬日手稿')
    ticket = parse(body)
    view = snapshot(source_records(), ticket.as_of)
    with pytest.raises(ValueError, match='未出现'):
        confirm_resolution(ticket, view, alias_records(), ConfirmationBook(),
                           '河岸旧调', None, 'H-3')


def test_pinned_score_that_becomes_invisible_is_not_swapped():
    body = base_request('河岸旧调')
    book = ConfirmationBook()
    ticket = parse(body)
    view = snapshot(source_records(), ticket.as_of)
    confirm_resolution(ticket, view, alias_records(), book, '河岸旧调', None, 'H-3')
    empty_view = snapshot([], ticket.as_of)
    from choirfolio.legacy_titles.service import recognize
    result = recognize(ticket, empty_view, alias_records(), book)
    assert result.mentions[0].status == '确认谱面未生效'
    assert result.resolved_ids == ()


def test_resolution_is_order_independent():
    body = base_request('河岸旧调 北山工坊 灯盏小调 冬日手稿')
    ticket = parse(body)
    view = snapshot(source_records(), ticket.as_of)
    forward = build_alias_register(alias_records(), ticket.as_of)
    reversed_register = build_alias_register(alias_records()[::-1], ticket.as_of)
    mentions = extract_mentions(ticket.text, forward)
    visible = {row.key for row in view.rows}
    assert resolve_mentions(mentions, forward, visible) == resolve_mentions(
        extract_mentions(ticket.text, reversed_register), reversed_register, visible)
    assert forward.stamp == reversed_register.stamp


def test_duplicate_registration_does_not_change_register():
    moment = parse(case_records()[0]['request']).as_of
    rows = alias_records()
    assert build_alias_register(rows, moment) == build_alias_register(rows + [rows[0]], moment)


def test_conflicting_alias_revisions_are_isolated():
    moment = parse(case_records()[0]['request']).as_of
    rows = deepcopy(alias_records())
    clash = deepcopy(rows[0])
    clash['score_id'] = 'H-7'
    register = build_alias_register(rows + [clash], moment)
    assert any(item.alias_id == 'A-1' and item.reason == '同一修订存在冲突'
               for item in register.isolated)
    assert all(item.alias_id != 'A-1' for item in register.rows)


def test_malformed_registration_is_isolated():
    moment = parse(case_records()[0]['request']).as_of
    rows = deepcopy(alias_records())
    broken = deepcopy(rows[0]); broken['alias'] = ''
    register = build_alias_register(rows + [broken], moment)
    assert any(item.reason.startswith('缺少') for item in register.isolated)


def test_existing_cases_have_no_legacy_mentions():
    # 内置单据文本不包含任何登记旧名，保证既有评估口径不被新通道改变
    for sample in case_records():
        receipt = chain(sample['request']).receipt()
        assert receipt['legacy_titles']['mentions'] == []
        assert receipt['legacy_titles']['resolved_ids'] == []
