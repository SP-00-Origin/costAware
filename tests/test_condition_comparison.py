"""Source comparison must distinguish checkout line endings from research changes."""
import hashlib
import zipfile

import pytest

from experiments.compare_conditions import compare_source_archives


def archived_header(folder, content):
    folder.mkdir()
    with zipfile.ZipFile(folder/'baseline_source.zip','w') as archive:
        archive.writestr('src/agent/prompts.py',content)
    return {'runtime': {'agent_model': {'digest':'fixed-model'}, 'dataset_sha256':'fixed-data',
        'source_sha256': {'src/agent/prompts.py':hashlib.sha256(content).hexdigest()}}}


def test_accepts_only_verified_line_ending_conversion(tmp_path):
    clean=archived_header(tmp_path/'clean',b'prompt = "same"\r\n')
    faulted=archived_header(tmp_path/'faulted',b'prompt = "same"\n')
    assert compare_source_archives(clean,faulted,tmp_path/'clean/events.jsonl',tmp_path/'faulted/events.jsonl') == ['src/agent/prompts.py']


def test_rejects_prompt_content_change_despite_different_line_endings(tmp_path):
    clean=archived_header(tmp_path/'clean',b'prompt = "changed"\r\n')
    faulted=archived_header(tmp_path/'faulted',b'prompt = "original"\n')
    with pytest.raises(ValueError,match='content differs'):
        compare_source_archives(clean,faulted,tmp_path/'clean/events.jsonl',tmp_path/'faulted/events.jsonl')


def test_rejects_archive_that_disagrees_with_recorded_hash(tmp_path):
    clean=archived_header(tmp_path/'clean',b'prompt = "same"\r\n')
    faulted=archived_header(tmp_path/'faulted',b'prompt = "same"\n')
    clean['runtime']['source_sha256']['src/agent/prompts.py']='incorrect-hash'
    with pytest.raises(ValueError,match='disagree with source hash'):
        compare_source_archives(clean,faulted,tmp_path/'clean/events.jsonl',tmp_path/'faulted/events.jsonl')
