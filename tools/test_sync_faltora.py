"""Tests for the local Faltora sync tool with a small sample fixture."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import sync_faltora

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / 'tools/testdata/faltora_sample'
CONTENT = ROOT / 'tools/content'


def copy_sample(tmp: Path, duplicate=False, bad_history=False, gap=False) -> tuple[Path, Path]:
    faltora = tmp / 'Faltora'
    content = tmp / 'content'
    shutil.copytree(SAMPLE, faltora)
    content.mkdir()
    versions = json.loads((CONTENT / 'versions.json').read_text())
    versions['entries'] = [entry for entry in versions['entries'] if entry['version'] not in ('1.29.0', '1.30.0', '1.31.0', '1.32.0', '1.33.0', '1.34.0', '1.35.0')]
    versions['startingPoint'] = '1.28.1'
    (content / 'versions.json').write_text(json.dumps(versions, ensure_ascii=False, indent=2) + '\n')
    changelog = json.loads((CONTENT / 'changelog.json').read_text())
    changelog['entries'] = [entry for entry in changelog['entries'] if entry['version'] not in ('1.29.0', '1.30.0', '1.31.0', '1.32.0', '1.33.0', '1.34.0', '1.35.0')]
    (content / 'changelog.json').write_text(json.dumps(changelog, ensure_ascii=False, indent=2) + '\n')
    for name in ('projects.json', 'seo.json'):
        shutil.copy2(CONTENT / name, content / name)
    # Bring the copied projects/seo baseline down to the sample's 1.28.1 state.
    project_text = (content / 'projects.json').read_text(encoding='utf-8')
    project_text = (project_text.replace('1.35.0', '1.28.1').replace('1.34.0', '1.28.1').replace('1.33.0', '1.28.1')
                    .replace('#v1-35-0', '#v1-28-1').replace('#v1-34-0', '#v1-28-1').replace('#v1-33-0', '#v1-28-1')
                    .replace('2027-01-02', '2027-01-01'))
    (content / 'projects.json').write_text(project_text, encoding='utf-8')
    seo_text = (content / 'seo.json').read_text(encoding='utf-8')
    seo_text = (seo_text.replace('53 Versionen', '46 Versionen').replace('53 versions', '46 versions')
                .replace('1.35.0', '1.28.1').replace('1.34.0', '1.28.1').replace('1.33.0', '1.28.1'))
    (content / 'seo.json').write_text(seo_text, encoding='utf-8')
    if duplicate:
        changelog = faltora / 'docs/CHANGELOG.md'
        text = changelog.read_text()
        marker = '## [1.29.0] – 01.01.2027 – P20 Neue Testfunktion\n\n### Neu\n- Neue Funktion für Vorlagen mit klarer Vorschau.\n- Suche und Filter zeigen Ergebnisse schneller.\n'
        changelog.write_text(text.replace('## [1.29.0]', marker + '\n## [1.29.0]', 1))
    if bad_history:
        version_file = faltora / 'core/version.php'
        text = version_file.read_text().replace("const FT_APP_VERSION = '1.29.0';", "const FT_APP_VERSION = '1.30.0';")
        text = text.replace(
            "['id' => 'P20', 'kind' => 'feature', 'version' => '1.29.0'",
            "['id' => 'P21', 'kind' => 'feature', 'version' => '1.30.0'")
        version_file.write_text(text)
    if gap:
        changelog = faltora / 'docs/CHANGELOG.md'
        text = changelog.read_text().replace('[1.29.0] – 01.01.2027 – P20', '[1.30.0] – 01.01.2027 – P21')
        changelog.write_text(text)
        version_file = faltora / 'core/version.php'
        text = version_file.read_text().replace("const FT_APP_VERSION = '1.29.0';", "const FT_APP_VERSION = '1.30.0';")
        text = text.replace(
            "['id' => 'P20', 'kind' => 'feature', 'version' => '1.29.0'",
            "['id' => 'P21', 'kind' => 'feature', 'version' => '1.30.0'")
        version_file.write_text(text)
    return faltora, content


def call(function, *args, **kwargs):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code, plan = function(*args, **kwargs)
    return code, plan, out.getvalue(), err.getvalue()


class SyncFaltoraTests(unittest.TestCase):
    def test_new_version_is_generated_with_source_and_news_is_not_touched(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory))
            before_changelog = json.loads((content / 'changelog.json').read_text())
            before_versions = json.loads((content / 'versions.json').read_text())['entries']
            code, plan, out, err = call(sync_faltora.run_apply, faltora, content)
            self.assertEqual(code, 0)
            self.assertEqual(plan['new_changelog'], ['1.29.0'])
            changelog = json.loads((content / 'changelog.json').read_text())['entries']
            self.assertEqual([entry['version'] for entry in changelog][:2], ['1.29.0', '1.28.1'])
            entry = changelog[0]
            self.assertEqual(entry['date'], '2027-01-01')
            self.assertEqual(entry['type'], 'feature')
            self.assertEqual(entry['summary']['de'], 'Neue Testfunktion')
            self.assertEqual(entry['summary']['en'], 'New test function')
            self.assertIn('Neue Funktion für Vorlagen mit klarer Vorschau.', entry['changes']['de'])
            self.assertTrue(entry['changes']['en'])
            self.assertIn('New feature for templates', entry['changes']['en'][0])
            self.assertIn('Faltora docs/CHANGELOG.md', entry['source'])
            self.assertIn('Faltora core/version.php', entry['source'])
            self.assertIs(entry['reviewed'], False)
            self.assertNotIn('news', entry)
            # Existing entries keep their text, order and news references.
            by_version = {item['version']: item for item in before_changelog['entries']}
            for existing in changelog[1:]:
                original = by_version[existing['version']]
                for field in ('date', 'type', 'summary', 'changes'):
                    self.assertEqual(existing[field], original[field])
                if 'news' in original:
                    self.assertEqual(existing.get('news'), original['news'])
                self.assertIs(existing['reviewed'], True)
                self.assertTrue(existing['source'])
            versions = json.loads((content / 'versions.json').read_text())
            self.assertEqual(versions['startingPoint'], '1.29.0')
            newest = versions['entries'][0]
            self.assertEqual(newest['version'], '1.29.0')
            self.assertEqual(newest['packageId'], 'faltora-2027-005')
            self.assertEqual(newest['source'], entry['source'])
            self.assertIs(newest['reviewed'], False)
            self.assertEqual([item['version'] for item in versions['entries'][1:]],
                             [item['version'] for item in before_versions])

    def test_second_run_is_idempotent_and_reviewed_text_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory))
            code, _, _, _ = call(sync_faltora.run_apply, faltora, content)
            self.assertEqual(code, 0)
            first_versions = (content / 'versions.json').read_bytes()
            first_changelog = (content / 'changelog.json').read_bytes()
            first_files = {path.name: path.read_bytes() for path in content.iterdir()}
            code, plan, out, _ = call(sync_faltora.run_apply, faltora, content)
            self.assertEqual(code, 0)
            self.assertEqual(plan['changed'], {})
            self.assertIn('Keine Änderungen.', out)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, first_files)
            code, plan, out, _ = call(sync_faltora.run_check, faltora, content)
            self.assertEqual(code, 0)
            self.assertEqual(plan['changed'], {})
            self.assertIn('Keine Unterschiede.', out)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, first_files)
            # Change the source text of an editorial entry; it must stay untouched.
            changelog_file = faltora / 'docs/CHANGELOG.md'
            changelog_file.write_text(changelog_file.read_text().replace(
                'Darstellung im Fuß verbessert.', 'Darstellung im Fuß deutlich umgebaut.'))
            code, plan, _, _ = call(sync_faltora.run_apply, faltora, content)
            self.assertEqual(code, 0)
            self.assertEqual(plan['changed'], {})
            self.assertEqual((content / 'changelog.json').read_bytes(), first_changelog)
            data = json.loads((content / 'changelog.json').read_text())['entries']
            existing = next(item for item in data if item['version'] == '1.28.1')
            self.assertEqual(existing['summary']['de'],
                             'Feinschliff der Oberfläche: vier Darstellungsfehler behoben und die Versionsanzeige zentralisiert.')

    def test_missing_proof_is_reported_and_nothing_is_invented(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory), bad_history=True)
            before = {path.name: path.read_bytes() for path in content.iterdir()}
            code, plan, out, _ = call(sync_faltora.run_check, faltora, content)
            self.assertEqual(code, 1)
            self.assertTrue(any('Kein Changelog-Beleg für Version 1.30.0' in point
                                for point in plan['open_points']), plan['open_points'])
            self.assertNotIn('1.30.0', plan['new_changelog'])
            self.assertIn('Trockenlauf', out)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)
            entries = json.loads((content / 'changelog.json').read_text())['entries']
            self.assertNotIn('1.30.0', {entry['version'] for entry in entries})
            versions = json.loads((content / 'versions.json').read_text())
            self.assertNotIn('1.30.0', {entry['version'] for entry in versions['entries']})

    def test_duplicate_version_is_reported_and_not_generated(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory), duplicate=True)
            code, plan, _, _ = call(sync_faltora.run_check, faltora, content)
            self.assertEqual(code, 1)
            self.assertTrue(any('Doppelte Version im Faltora-Changelog: 1.29.0 (2 Einträge)' in point
                                for point in plan['open_points']), plan['open_points'])
            self.assertEqual(plan['new_changelog'], [])
            entries = json.loads((content / 'changelog.json').read_text())['entries']
            self.assertNotIn('1.29.0', {entry['version'] for entry in entries})

    def test_gap_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory), gap=True)
            code, plan, out, _ = call(sync_faltora.run_check, faltora, content)
            self.assertEqual(code, 1)
            self.assertTrue(any('Lücke im Faltora-Stand: 1.28.1 bis 1.30.0' in point
                                for point in plan['open_points']), plan['open_points'])
            self.assertIn('1.30.0', plan['new_changelog'])
            self.assertIn('Lücke im Faltora-Stand', out)

    def test_missing_clone_fails_without_changing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            faltora, content = copy_sample(tmp)
            before = {path.name: path.read_bytes() for path in content.iterdir()}
            missing = tmp / 'missing-faltora'
            code, _, out, err = call(sync_faltora.run_check, missing, content)
            self.assertEqual(code, 1)
            self.assertIn('Faltora-Klon nicht gefunden', err)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)
            code, _, _, err = call(sync_faltora.run_apply, missing, content)
            self.assertEqual(code, 1)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)

    def test_dry_run_does_not_write_and_apply_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory))
            before = {path.name: path.read_bytes() for path in content.iterdir()}
            code, plan, out, _ = call(sync_faltora.run_check, faltora, content)
            self.assertEqual(code, 1)
            self.assertTrue(plan['changed'])
            self.assertIn('Trockenlauf', out)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)
            # The default CLI mode is also a dry run.
            out_text, err_text = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out_text), contextlib.redirect_stderr(err_text):
                self.assertEqual(sync_faltora.main(['--faltora', str(faltora), '--content-dir', str(content)]), 1)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)
            out_text = io.StringIO()
            with contextlib.redirect_stdout(out_text):
                self.assertEqual(sync_faltora.main(['--apply', '--faltora', str(faltora),
                                                    '--content-dir', str(content)]), 0)
            self.assertNotEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)
            written = {path.name: path.read_bytes() for path in content.iterdir()}
            out_text = io.StringIO()
            with contextlib.redirect_stdout(out_text):
                self.assertEqual(sync_faltora.main(['--apply', '--faltora', str(faltora),
                                                    '--content-dir', str(content)]), 0)
            self.assertIn('Keine Änderungen.', out_text.getvalue())
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, written)

    def test_projects_and_seo_sourced_fields_updated_and_editorial_text_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory))
            before_projects = json.loads((content / 'projects.json').read_text())
            before_seo = json.loads((content / 'seo.json').read_text())
            code, plan, _, err = call(sync_faltora.run_apply, faltora, content)
            self.assertEqual(code, 0, err)
            projects = json.loads((content / 'projects.json').read_text())
            seo = json.loads((content / 'seo.json').read_text())
            faltora_project = next(p for p in projects['projects'] if p['id'] == 'faltora')
            self.assertEqual(faltora_project['version'], '1.29.0')
            self.assertEqual(faltora_project['date'], '2027-01-01')
            self.assertEqual(faltora_project['lastModified'], '2027-01-01')
            self.assertIn('1.29.0', faltora_project['statusText']['de'])
            self.assertIn('Es gibt noch keinen öffentlichen Download', faltora_project['statusText']['de'])
            self.assertIn('Faltora Studio 1.28.1', faltora_project['statusText']['de'])
            self.assertIn('18 WebP-Dateien', faltora_project['statusText']['de'])
            self.assertIn('1.29.0', faltora_project['statusText']['en'])
            self.assertIn('There is no public download yet', faltora_project['statusText']['en'])
            for locale in ('de', 'en'):
                self.assertTrue(faltora_project['links'][locale][0]['href'].endswith('#v1-29-0'))
                self.assertIn('1.29.0', faltora_project['links'][locale][0]['label'])
            agutroil = next(p for p in projects['projects'] if p['id'] == 'agutroil')
            self.assertEqual(agutroil['statusText'], before_projects['projects'][1]['statusText'])
            self.assertEqual(agutroil['links']['de'][0]['href'], '/changelog/#v1-29-0')
            for key in ('/changelog/', '/en/changelog/'):
                title = seo['pages'][key]['title']
                description = seo['pages'][key]['description']
                self.assertIn('1.29.0', description)
                expected_count = str(len(json.loads((content / 'changelog.json').read_text())['entries']))
                self.assertIn(expected_count, title)
                self.assertIn(expected_count, description)
            for key, page in before_seo['pages'].items():
                if key not in ('/changelog/', '/en/changelog/'):
                    self.assertEqual(seo['pages'][key], page)
            self.assertNotIn('1.33.0', json.dumps(seo, ensure_ascii=False))
            self.assertNotIn('1.35.0', json.dumps(seo, ensure_ascii=False))
            self.assertNotIn('1.34.0', json.dumps(seo, ensure_ascii=False))
            self.assertIsNotNone(plan['changed'])
            self.assertTrue(any(path.name == 'projects.json' for path in plan['changed']))
            self.assertTrue(any(path.name == 'seo.json' for path in plan['changed']))

    def test_missing_source_file_fails_clearly_without_changing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            faltora, content = copy_sample(Path(directory))
            (faltora / 'docs/CHANGELOG.md').unlink()
            before = {path.name: path.read_bytes() for path in content.iterdir()}
            code, _, out, err = call(sync_faltora.run_check, faltora, content)
            self.assertEqual(code, 1)
            self.assertIn('CHANGELOG.md', err)
            self.assertTrue(err.strip())
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)
            code, _, _, err = call(sync_faltora.run_apply, faltora, content)
            self.assertEqual(code, 1)
            self.assertIn('CHANGELOG.md', err)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)

    def test_release_file_has_expected_ceiling(self):
        data = sync_faltora.load_release_limit()
        self.assertEqual(data, {'abgenommen_bis': '1.35.0', 'stand': '2027-01-02',
                                'quelle': '/home/deister/Faltora'})

    def test_release_limit_rejects_source_versions_above_ceiling(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            faltora, content = copy_sample(tmp)
            release = tmp / 'freigabe.json'
            release.write_text(json.dumps({'abgenommen_bis': '1.28.1', 'stand': '2027-01-02',
                                           'quelle': str(faltora)}) + '\n')
            before = {path.name: path.read_bytes() for path in content.iterdir()}
            code, plan, out, err = call(sync_faltora.run_check, faltora, content, release_file=release)
            self.assertEqual(code, 1)
            self.assertEqual(plan['release_limit']['abgenommen_bis'], '1.28.1')
            self.assertEqual(plan['new_changelog'], [])
            self.assertIn('1.29.0', plan['source_above_limit'])
            self.assertIn('abgelehnt', err)
            self.assertEqual(plan['changed'], {})
            code, plan, out, err = call(sync_faltora.run_apply, faltora, content, release_file=release)
            self.assertEqual(code, 1)
            self.assertIn('abgelehnt', err)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)

    def test_content_above_release_limit_fails_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            faltora, content = copy_sample(tmp)
            versions = json.loads((content / 'versions.json').read_text())
            versions['entries'].insert(0, {
                'version': '1.29.0', 'type': 'feature', 'date': '2027-01-01',
                'packageId': 'faltora-2027-099', 'summary': 'Test', 'source': 'Test', 'reviewed': True})
            (content / 'versions.json').write_text(json.dumps(versions, ensure_ascii=False, indent=2) + '\n')
            before = {path.name: path.read_bytes() for path in content.iterdir()}
            release = tmp / 'freigabe.json'
            release.write_text(json.dumps({'abgenommen_bis': '1.28.1', 'stand': '2027-01-02',
                                           'quelle': str(faltora)}) + '\n')
            code, plan, out, err = call(sync_faltora.run_check, faltora, content, release_file=release)
            self.assertEqual(code, 1)
            self.assertTrue(plan['limit_errors'])
            self.assertIn('überschreiten die Freigabegrenze 1.28.1', err)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)

    def test_release_limit_rejects_source_below_portfolio_state(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            faltora, content = copy_sample(tmp)
            versions = json.loads((content / 'versions.json').read_text())
            versions['startingPoint'] = '1.30.0'
            (content / 'versions.json').write_text(json.dumps(versions, ensure_ascii=False, indent=2) + '\n')
            before = {path.name: path.read_bytes() for path in content.iterdir()}
            code, plan, out, err = call(sync_faltora.run_check, faltora, content)
            self.assertEqual(code, 1)
            self.assertEqual(plan['source_below_content'], ['1.29.0', '1.30.0'])
            self.assertEqual(plan['changed'], {})
            self.assertIn('Rückstufung', err)
            self.assertEqual({path.name: path.read_bytes() for path in content.iterdir()}, before)

    def test_version_mentions_ignore_arbitrary_numbers(self):
        self.assertEqual(sync_faltora.versions_in_text('| Wert | 363.546 | 2.35 |'), set())
        self.assertEqual(sync_faltora.versions_in_text('Version **1.22.0** und Version: 0.7.0'),
                         {'1.22.0', '0.7.0'})


if __name__ == '__main__':
    unittest.main()
