import re
import os
import zipfile
import tempfile
from typing import Optional, Dict, Any

class LogParser:
    """NVIDIA bug report log parser"""
    
    def __init__(self):
        self.content = ""
        self.lines = []
        
    def parse_file(self, file_path: str) -> str:
        """Parse log file, support .log, .log.gz, .zip"""
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == '.zip':
            return self._parse_zip(file_path)
        elif ext == '.gz':
            return self._parse_gz(file_path)
        else:
            return self._parse_plain(file_path)
    
    def parse_content(self, content: str):
        """Parse log content directly"""
        self.content = content
        self.lines = content.split('\n')
        return self
    
    def _parse_zip(self, zip_path: str) -> str:
        """Extract and parse ZIP file"""
        with zipfile.ZipFile(zip_path, 'r') as zf:
            for name in zf.namelist():
                if 'nvidia-bug-report' in name.lower() and name.endswith('.log'):
                    with zf.open(name) as f:
                        content = f.read().decode('utf-8', errors='ignore')
                        self.content = content
                        self.lines = content.split('\n')
                        return content
            raise ValueError("No nvidia-bug-report.log found in ZIP")
    
    def _parse_gz(self, gz_path: str) -> str:
        """Parse gzip file (also handles fake .gz files with plain text)"""
        try:
            import gzip
            with gzip.open(gz_path, 'rt', errors='ignore') as f:
                content = f.read()
                self.content = content
                self.lines = content.split('\n')
                return content
        except:
            with open(gz_path, 'r', errors='ignore') as f:
                content = f.read()
                self.content = content
                self.lines = content.split('\n')
                return content
    
    def _parse_plain(self, log_path: str) -> str:
        """Parse plain text file"""
        with open(log_path, 'r', errors='ignore') as f:
            content = f.read()
            self.content = content
            self.lines = content.split('\n')
            return content
    
    def find_section(self, start_pattern: str, end_pattern: Optional[str] = None) -> list:
        """Find a section in log"""
        result = []
        in_section = False
        
        for line in self.lines:
            if start_pattern in line:
                in_section = True
            
            if in_section:
                result.append(line)
                if end_pattern and end_pattern in line:
                    break
                    
        return result
    
    def extract_nvidia_smi(self) -> Dict[str, Any]:
        """Extract nvidia-smi query output"""
        smi_section = self.find_section('==============NVSMI LOG==============')
        
        if not smi_section:
            return {}
        
        data = {}
        current_gpu = None
        gpu_data = {}
        
        for line in smi_section:
            if line.startswith('GPU '):
                current_gpu = line.strip()
                gpu_data = {}
                data[current_gpu] = gpu_data
            elif ':' in line and current_gpu:
                parts = line.split(':', 1)
                if len(parts) == 2:
                    key = parts[0].strip()
                    value = parts[1].strip()
                    gpu_data[key] = value
                    
        return data
    
    def extract_xid_errors(self) -> list:
        """Extract XID errors from log"""
        xid_pattern = re.compile(r'NVRM:\s+Xid.*|NVRM.*XID.*')
        xid_errors = []
        
        for line in self.lines:
            if xid_pattern.search(line):
                xid_errors.append(line.strip())
                
        return xid_errors
    
    def extract_kernel_messages(self) -> list:
        """Extract NVRM kernel messages"""
        nvrm_pattern = re.compile(r'.*NVRM.*')
        messages = []
        
        for line in self.lines:
            if nvrm_pattern.search(line):
                messages.append(line.strip())
                
        return messages
