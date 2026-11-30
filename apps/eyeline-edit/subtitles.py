"""Validate editable SRT without changing source speech or word timings."""
import re

def validate_srt(text):
    if not text.strip():
        raise ValueError('Los subtítulos están vacíos.')
    previous = 0
    for block in re.split(r'\n\s*\n', text.strip().replace('\r\n', '\n')):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].isdigit():
            raise ValueError('Cada bloque necesita número, intervalo y texto.')
        match = re.fullmatch(r'(\d{2,}):([0-5]\d):([0-5]\d),(\d{3}) --> (\d{2,}):([0-5]\d):([0-5]\d),(\d{3})', lines[1])
        if not match:
            raise ValueError('Intervalo inválido: ' + lines[1])
        n = list(map(int, match.groups()))
        start = n[0]*3600+n[1]*60+n[2]+n[3]/1000
        end = n[4]*3600+n[5]*60+n[6]+n[7]/1000
        if start < previous or end <= start or not '\n'.join(lines[2:]).strip():
            raise ValueError('Revisa el orden, duración y texto de los subtítulos.')
        previous = end
