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
        """Parse log file, support .log, .log.gz, .zip, .tgz, .tar.gz"""
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext == '.zip':
            return self._parse_zip(file_path)
        elif ext == '.gz':
            # Check if it's actually a .tar.gz file
            if file_path.lower().endswith('.tar.gz') or file_path.lower().endswith('.tgz'):
                return self._parse_tgz(file_path)
            else:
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

    def _parse_tgz(self, tgz_path: str) -> str:
        """Extract and parse TGZ file"""
        import tarfile
        import gzip
        try:
            with tarfile.open(tgz_path, 'r:gz') as tf:
                # First, look for nvidia-bug-report.log files
                for member in tf.getmembers():
                    if member.isfile() and 'nvidia-bug-report' in member.name.lower():
                        if member.name.endswith('.log'):
                            f = tf.extractfile(member)
                            if f:
                                content = f.read().decode('utf-8', errors='ignore')
                                self.content = content
                                self.lines = content.split('\n')
                                return content
                        elif member.name.endswith('.log.gz'):
                            f = tf.extractfile(member)
                            if f:
                                # Decompress the gzipped file
                                try:
                                    compressed_content = f.read()
                                    content = gzip.decompress(compressed_content).decode('utf-8', errors='ignore')
                                    self.content = content
                                    self.lines = content.split('\n')
                                    return content
                                except:
                                    # If gzip decompression fails, try reading as plain text
                                    f.seek(0)  # Reset file pointer to beginning
                                    content = f.read().decode('utf-8', errors='ignore')
                                    self.content = content
                                    self.lines = content.split('\n')
                                    return content
                # If no specific nvidia-bug-report log found, look for any .log or .log.gz files
                for member in tf.getmembers():
                    if member.isfile():
                        if member.name.endswith('.log'):
                            f = tf.extractfile(member)
                            if f:
                                content = f.read().decode('utf-8', errors='ignore')
                                self.content = content
                                self.lines = content.split('\n')
                                return content
                        elif member.name.endswith('.log.gz'):
                            f = tf.extractfile(member)
                            if f:
                                # Decompress the gzipped file
                                try:
                                    compressed_content = f.read()
                                    content = gzip.decompress(compressed_content).decode('utf-8', errors='ignore')
                                    self.content = content
                                    self.lines = content.split('\n')
                                    return content
                                except:
                                    # If gzip decompression fails, try reading as plain text
                                    f.seek(0)  # Reset file pointer to beginning
                                    content = f.read().decode('utf-8', errors='ignore')
                                    self.content = content
                                    self.lines = content.split('\n')
                                    return content
            raise ValueError("No log file found in TGZ")
        except tarfile.TarError as e:
            raise ValueError(f"Failed to extract TGZ file: {str(e)}")
    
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
