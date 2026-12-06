"""Read-only local resource/server inspection; no install, pull or generation."""
from datetime import datetime, timezone
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time

from learnloop.providers.base import ProviderError
from learnloop.providers.ollama import OllamaProvider, SUPPORTED_SERVER_VERSIONS


def command(arguments):
    try:
        result = subprocess.run(arguments,capture_output=True,text=True,timeout=10)
        return result.stdout if result.returncode == 0 else None
    except (OSError,subprocess.TimeoutExpired):
        return None


def diagnose(config):
    disk = shutil.disk_usage(Path.cwd())
    memory = command(['memory_pressure']) if platform.system() == 'Darwin' else None
    total = command(['sysctl','-n','hw.memsize']) if platform.system() == 'Darwin' else None
    if total and total.strip().isdigit():
        memory_bytes = int(total)
    else:
        match = re.search(r'The system has (\d+)',memory or '')
        memory_bytes = int(match.group(1)) if match else None
    free = re.search(r'System-wide memory free percentage: (\d+)%',memory or '')
    report = {'checked_at':datetime.now(timezone.utc).isoformat(),'platform':platform.system(),
        'physical_memory_bytes':memory_bytes,'memory_pressure_free_percent':int(free.group(1)) if free else None,
        'memory_note':'macOS pressure indicator, not guaranteed model-available RAM; free pages alone are misleading',
        'disk_free_bytes':disk.free,'disk_total_bytes':disk.total,
        'ollama_cli_found':shutil.which('ollama') is not None,
        'project_runtime_found':(Path('artifacts/ollama/runtime/0.40.21/ollama')).is_file(),
        'project_model_directory_exists':Path('artifacts/ollama/models').is_dir(),
        'ollama_app_found':any(p.exists() for p in (Path('/Applications/Ollama.app'),Path.home()/'Applications/Ollama.app')),
        'default_model_directory_exists':(Path.home()/'.ollama/models').exists(),
        'server_version':None,'installed_models':None,'server_error':None,
        'source_reviewed_server_versions':sorted(SUPPORTED_SERVER_VERSIONS),
        'downloads_performed':False,'generation_performed':False}
    provider = OllamaProvider(config)
    try:
        deadline=time.monotonic()+min(3,config.timeout)
        report['server_version']=provider.json_request('GET','/api/version',deadline).get('version')
        models=provider.json_request('GET','/api/tags',deadline).get('models')
        if not isinstance(models,list) or any(not isinstance(m,dict) for m in models):
            raise ProviderError('metadata_unavailable')
        report['installed_models']=[{key:m.get(key) for key in ('name','digest','size','details')} for m in models]
    except ProviderError as exc:
        report['server_error']=exc.code
    finally:
        provider.close()
    return report
