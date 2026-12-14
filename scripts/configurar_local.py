"""Prepare local Docker Compose credentials without changing existing databases."""
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / 'docker' / '.env'
KEYS = ('POSTGRES_PASSWORD', 'BOOTSTRAP_ADMIN_PASSWORD', 'BIBLIOTECA_WEB_CLIENT_ID', 'BIBLIOTECA_WEB_CLIENT_SECRET', 'GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET')


def docker(*args):
    environment = os.environ.copy()
    for key in KEYS:
        environment.pop(key, None)
    try:
        result = subprocess.run(['docker', *args], cwd=ROOT, env=environment,
                                capture_output=True, text=True, encoding='utf-8', errors='replace')
    except OSError:
        raise RuntimeError('Docker indisponivel. Nenhuma configuracao validada.') from None
    if result.returncode:
        raise RuntimeError('Falha na consulta ou validacao Docker. Verifique Docker Desktop e a configuracao local sem divulgar senhas.')
    return result.stdout


def validate():
    docker('compose', '--env-file', 'docker/.env', '-f', 'docker/compose.yaml', 'config', '--quiet')


def configure():
    if ENV.exists():
        validate()
        print('.env existente preservado. Configuracao Compose validada.')
        return
    # Fail closed if related resources exist, even if containers are stopped.
    containers = docker('ps', '-a', '--format', '{{.Names}} {{.Label "com.docker.compose.project"}}')
    volumes = docker('volume', 'ls', '--format', '{{.Name}} {{.Label "com.docker.compose.project"}}')
    if 'biblioteca' in (containers + '\n' + volumes).lower():
        raise RuntimeError('Recursos da Biblioteca existentes sem .env. Recupere a configuracao anterior; nenhuma senha nova gerada.')
    values = {
        'POSTGRES_PASSWORD': secrets.token_hex(24),
        'BOOTSTRAP_ADMIN_PASSWORD': secrets.token_hex(24),
        'BIBLIOTECA_WEB_CLIENT_ID': 'biblioteca-web-local',
        'BIBLIOTECA_WEB_CLIENT_SECRET': secrets.token_hex(24),
        'GOOGLE_CLIENT_ID': 'google-login-nao-configurado',
        'GOOGLE_CLIENT_SECRET': 'google-login-nao-configurado',
    }
    with ENV.open('x', encoding='utf-8', newline='\n') as file:
        file.write('# Configuracao local. Nao versionar.\n')
        file.writelines(f'{key}={values[key]}\n' for key in KEYS)
    try:
        validate()
    except Exception:
        ENV.unlink()
        raise
    print('.env criado com credenciais aleatorias. Configuracao Compose validada.')
    print('Login Google opcional nao configurado. Nenhum valor de credencial exibido.')


if __name__ == '__main__':
    try:
        configure()
        print('Nenhum container ou banco alterado.')
    except (RuntimeError, OSError) as error:
        print(str(error) if isinstance(error, RuntimeError) else 'Falha ao acessar configuracao local.', file=sys.stderr)
        sys.exit(1)
