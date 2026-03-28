import re
from typing import Dict, Any, List

class GPUExtractor:
    """Extract GPU hardware information from log"""
    
    def __init__(self, log_content: str):
        self.content = log_content
        self.lines = log_content.split('\n')
        
    def extract_all(self) -> Dict[str, Any]:
        """Extract all GPU information"""
        return {
            'basic_info': self.extract_basic_info(),
            'memory': self.extract_memory_info(),
            'pci_info': self.extract_pci_info(),
            'driver': self.extract_driver_info(),
            'compute': self.extract_compute_info()
        }
    
    def extract_basic_info(self) -> Dict[str, str]:
        """Extract basic GPU info"""
        info = {}
        
        smi_match = re.search(
            r'==============NVSMI LOG==============.*?(?=____________|$)',
            self.content,
            re.DOTALL
        )
        smi_section = smi_match.group(0) if smi_match else self.content
        
        patterns = {
            'product_name': r'Product Name\s*:\s*(.+)',
            'product_brand': r'Product Brand\s*:\s*(.+)',
            'serial_number': r'Serial Number\s*:\s*(.+)',
            'gpu_uuid': r'GPU UUID\s*:\s*(.+)',
            'vbios_version': r'VBIOS Version\s*:\s*(.+)',
            'minor_number': r'Minor Number\s*:\s*(.+)',
            'multi_gpu_board': r'MultiGPU Board\s*:\s*(.+)',
            'board_id': r'Board ID\s*:\s*(.+)',
            'gpu_part_number': r'GPU Part Number\s*:\s*(.+)',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, smi_section)
            if match:
                info[key] = match.group(1).strip()
                
        return info
    
    def extract_memory_info(self) -> Dict[str, Any]:
        """Extract memory information"""
        memory = {}
        
        fb_patterns = {
            'total': r'FB Memory Usage.*?Total\s*:\s*(\d+)\s*MiB',
            'used': r'FB Memory Usage.*?Used\s*:\s*(\d+)\s*MiB',
            'free': r'FB Memory Usage.*?Free\s*:\s*(\d+)\s*MiB',
        }
        
        for key, pattern in fb_patterns.items():
            match = re.search(pattern, self.content, re.DOTALL)
            if match:
                memory[key] = match.group(1).strip()
        
        bar1_patterns = {
            'bar1_total': r'BAR1 Memory Usage.*?Total\s*:\s*(\d+)\s*MiB',
            'bar1_used': r'BAR1 Memory Usage.*?Used\s*:\s*(\d+)\s*MiB',
            'bar1_free': r'BAR1 Memory Usage.*?Free\s*:\s*(\d+)\s*MiB',
        }
        
        for key, pattern in bar1_patterns.items():
            match = re.search(pattern, self.content)
            if match:
                memory[key] = match.group(1).strip()
                
        return memory
    
    def extract_pci_info(self) -> Dict[str, str]:
        """Extract PCI information"""
        pci = {}
        
        patterns = {
            'bus': r'Bus\s*:\s*(0x[0-9a-fA-F]+)',
            'device': r'Device\s*:\s*(0x[0-9a-fA-F]+)',
            'domain': r'Domain\s*:\s*(0x[0-9a-fA-F]+)',
            'device_id': r'Device Id\s*:\s*(0x[0-9a-fA-F]+)',
            'bus_id': r'Bus Id\s*:\s*([0-9a-fA-F:.]+)',
            'sub_system_id': r'Sub System Id\s*:\s*(0x[0-9a-fA-F]+)',
            'pcie_gen_max': r'PCIe Generation\s*Max\s*:\s*(\d+)',
            'pcie_gen_current': r'PCIe Generation\s*Current\s*:\s*(\d+)',
            'link_width_max': r'Link Width\s*Max\s*:\s*(\d+x)',
            'link_width_current': r'Link Width\s*Current\s*:\s*(\d+x)',
            'replays_since_reset': r'Replays Since Reset\s*:\s*(\d+)',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, self.content)
            if match:
                pci[key] = match.group(1).strip()
                
        return pci
    
    def extract_driver_info(self) -> Dict[str, str]:
        """Extract driver information"""
        driver = {}
        
        patterns = {
            'driver_version': r'Driver Version\s*:\s*([0-9.]+)',
            'cuda_version': r'CUDA Version\s*:\s*([0-9.]+)',
            'timestamp': r'Timestamp\s*:\s*(.+)',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, self.content)
            if match:
                driver[key] = match.group(1).strip()
                
        return driver
    
    def extract_compute_info(self) -> Dict[str, Any]:
        """Extract compute capabilities"""
        compute = {}
        
        patterns = {
            'compute_mode': r'Compute Mode\s*:\s*(.+)',
            'utilization_gpu': r'Utilization.*?Gpu\s*:\s*(\d+)\s*%',
            'utilization_memory': r'Utilization.*?Memory\s*:\s*(\d+)\s*%',
            'utilization_encoder': r'Utilization.*?Encoder\s*:\s*(\d+)\s*%',
            'utilization_decoder': r'Utilization.*?Decoder\s*:\s*(\d+)\s*%',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, self.content)
            if match:
                compute[key] = match.group(1).strip()
                
        return compute
