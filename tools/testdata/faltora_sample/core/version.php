<?php
declare(strict_types=1);

const FT_APP_VERSION_BASE = '1.27.0';
const FT_APP_VERSION = '1.29.0';

return [
    'version' => FT_APP_VERSION,
    'history' => [
        ['id' => 'P16B', 'kind' => 'baseline', 'version' => '1.27.0', 'previous' => '1.27.0', 'date' => '2027-01-01', 'title' => 'E11 Kundenprobe Teil 2 (Ausgangsversion v1.27.0)'],
        ['id' => 'P17', 'kind' => 'feature', 'version' => '1.28.0', 'previous' => '1.27.0', 'date' => '2027-01-01', 'title' => 'Englisch vollständig'],
        ['id' => 'P18', 'kind' => 'fix', 'version' => '1.28.1', 'previous' => '1.28.0', 'date' => '2027-01-01', 'title' => 'Feinschliff Oberfläche'],
        ['id' => 'P19', 'kind' => 'tooling', 'version' => '1.28.1', 'previous' => '1.28.1', 'date' => '2027-01-01', 'title' => 'Zentrale Versionsverwaltung nach neuer Richtlinie'],
        ['id' => 'P20', 'kind' => 'feature', 'version' => '1.29.0', 'previous' => '1.28.1', 'date' => '2027-01-01', 'title' => 'Neue Testfunktion'],
    ],
];
