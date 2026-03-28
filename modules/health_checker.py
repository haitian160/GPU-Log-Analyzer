import re
from typing import Dict, Any, List

class HealthChecker:
    """GPU Health Status Checker"""
    
    def __init__(self, log_content: str):
        self.content = log_content
        
    def check_health(self) -> Dict[str, Any]:
        """Perform comprehensive health check"""
        return {
            'temperature': self._check_temperature(),
            'thermal_throttle': self._check_thermal_throttle(),
            'power': self._check_power(),
            'ecc': self._check_ecc(),
            'performance': self._check_performance_state(),
            'pcie_health': self._check_pcie_health(),
            'fan': self._check_fan(),
            'overall_status': self._determine_overall_status()
        }
    
    def _check_temperature(self) -> Dict[str, Any]:
        """Check temperature status"""
        temp_data = {}
        
        patterns = {
            'current': r'GPU Current Temp\s*:\s*(\d+)\s*C',
            'shutdown': r'GPU Shutdown Temp\s*:\s*(\d+)\s*C',
            'slowdown': r'GPU Slowdown Temp\s*:\s*(\d+)\s*C',
            'max_operating': r'GPU Max Operating Temp\s*:\s*(\d+)\s*C',
            'memory_temp': r'Memory Current Temp\s*:\s*(\d+)\s*C',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, self.content)
            if match:
                temp_data[key] = match.group(1)
        
        temp_data['status'] = 'unknown'
        if 'current' in temp_data and 'slowdown' in temp_data:
            try:
                current = int(temp_data['current'])
                slowdown = int(temp_data['slowdown'])
                if current >= slowdown:
                    temp_data['status'] = 'critical'
                elif current >= slowdown - 10:
                    temp_data['status'] = 'warning'
                else:
                    temp_data['status'] = 'normal'
            except:
                pass
                
        return temp_data
    
    def _check_thermal_throttle(self) -> Dict[str, Any]:
        """Check thermal throttle status"""
        thermal = {}
        
        throttle_patterns = {
            'hw_thermal_slowdown': r'HW Thermal Slowdown\s*:\s*(\w+)',
            'sw_thermal_slowdown': r'SW Thermal Slowdown\s*:\s*(\w+)',
            'hw_power_brake': r'HW Power Brake Slowdown\s*:\s*(\w+)',
            'idle': r'Idle\s*:\s*(\w+)',
        }
        
        for key, pattern in throttle_patterns.items():
            match = re.search(pattern, self.content)
            if match:
                thermal[key] = match.group(1)
        
        is_throttling = any(
            v.lower() == 'active' 
            for v in thermal.values() 
            if v.lower() != 'not active'
        )
        
        thermal['status'] = 'throttling' if is_throttling else 'normal'
        
        return thermal
    
    def _check_power(self) -> Dict[str, Any]:
        """Check power status"""
        power_data = {}
        
        patterns = {
            'power_draw': r'Power Draw\s*:\s*([0-9.]+)\s*W',
            'power_limit': r'Power Limit\s*:\s*([0-9.]+)\s*W',
            'default_power_limit': r'Default Power Limit\s*:\s*([0-9.]+)\s*W',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, self.content)
            if match:
                power_data[key] = match.group(1)
        
        power_data['status'] = 'unknown'
        if 'power_draw' in power_data and 'power_limit' in power_data:
            try:
                draw = float(power_data['power_draw'])
                limit = float(power_data['power_limit'])
                if draw > limit * 0.95:
                    power_data['status'] = 'critical'
                elif draw > limit * 0.8:
                    power_data['status'] = 'warning'
                else:
                    power_data['status'] = 'normal'
            except:
                pass
                
        return power_data
    
    def _check_ecc(self) -> Dict[str, Any]:
        """Check ECC error status"""
        ecc_data = {}
        
        sbe_patterns = {
            'device_memory_sbe': r'Single Bit.*Device Memory\s*:\s*(N/A|\d+)',
            'register_file_sbe': r'Single Bit.*Register File\s*:\s*(N/A|\d+)',
            'l1_cache_sbe': r'Single Bit.*L1 Cache\s*:\s*(N/A|\d+)',
            'l2_cache_sbe': r'Single Bit.*L2 Cache\s*:\s*(N/A|\d+)',
            'texture_memory_sbe': r'Single Bit.*Texture Memory\s*:\s*(N/A|\d+)',
        }
        
        dbe_patterns = {
            'device_memory_dbe': r'Double Bit.*Device Memory\s*:\s*(N/A|\d+)',
            'register_file_dbe': r'Double Bit.*Register File\s*:\s*(N/A|\d+)',
            'l1_cache_dbe': r'Double Bit.*L1 Cache\s*:\s*(N/A|\d+)',
            'l2_cache_dbe': r'Double Bit.*L2 Cache\s*:\s*(N/A|\d+)',
            'texture_memory_dbe': r'Double Bit.*Texture Memory\s*:\s*(N/A|\d+)',
        }
        
        for key, pattern in sbe_patterns.items():
            match = re.search(pattern, self.content)
            if match:
                ecc_data[key] = match.group(1)
                
        for key, pattern in dbe_patterns.items():
            match = re.search(pattern, self.content)
            if match:
                ecc_data[key] = match.group(1)
        
        ecc_data['status'] = 'unknown'
        
        has_dbe = any(
            v not in ['N/A', '0', '']
            for k, v in ecc_data.items()
            if 'dbe' in k
        )
        
        has_sbe = any(
            v not in ['N/A', '0', '']
            for k, v in ecc_data.items()
            if 'sbe' in k
        )
        
        if has_dbe:
            ecc_data['status'] = 'critical'
        elif has_sbe:
            ecc_data['status'] = 'warning'
        else:
            ecc_data['status'] = 'normal'
            
        return ecc_data
    
    def _check_performance_state(self) -> Dict[str, Any]:
        """Check performance state"""
        perf = {}
        
        match = re.search(r'Performance State\s*:\s*(\w+)', self.content)
        if match:
            perf['state'] = match.group(1)
            
        perf['status'] = 'normal'
        if 'state' in perf:
            if perf['state'] in ['P0', 'P1', 'P2']:
                perf['status'] = 'high_performance'
            elif perf['state'] in ['P8', 'P9']:
                perf['status'] = 'idle'
            elif perf['state'] in ['P3', 'P4']:
                perf['status'] = 'low_power'
                
        return perf
    
    def _check_pcie_health(self) -> Dict[str, Any]:
        """Check PCIe health"""
        pcie = {}
        
        patterns = {
            'replays': r'Replays Since Reset\s*:\s*(\d+)',
            'replay_rollovers': r'Replay Number Rollovers\s*:\s*(\d+)',
            'tx_throughput': r'Tx Throughput\s*:\s*(\d+)\s*KB/s',
            'rx_throughput': r'Rx Throughput\s*:\s*(\d+)\s*KB/s',
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, self.content)
            if match:
                pcie[key] = match.group(1)
        
        pcie['status'] = 'normal'
        if 'replays' in pcie:
            try:
                if int(pcie['replays']) > 10:
                    pcie['status'] = 'warning'
                if int(pcie['replays']) > 100:
                    pcie['status'] = 'critical'
            except:
                pass
                
        return pcie
    
    def _check_fan(self) -> Dict[str, Any]:
        """Check fan status"""
        fan = {}
        
        match = re.search(r'Fan Speed\s*:\s*(N/A|\d+)\s*%?', self.content)
        if match:
            fan['speed'] = match.group(1)
            
        if 'speed' in fan:
            if fan['speed'] == 'N/A':
                fan['status'] = 'not_available'
            else:
                try:
                    speed = int(fan['speed'])
                    if speed == 0:
                        fan['status'] = 'critical'
                    elif speed < 30:
                        fan['status'] = 'warning'
                    else:
                        fan['status'] = 'normal'
                except:
                    fan['status'] = 'unknown'
        else:
            fan['status'] = 'unknown'
            
        return fan
    
    def _determine_overall_status(self) -> Dict[str, Any]:
        """Determine overall health status"""
        health = {
            'temperature': self._check_temperature(),
            'thermal_throttle': self._check_thermal_throttle(),
            'power': self._check_power(),
            'ecc': self._check_ecc(),
            'performance': self._check_performance_state(),
            'pcie_health': self._check_pcie_health(),
            'fan': self._check_fan(),
        }
        
        statuses = []
        
        temp_status = health.get('temperature', {}).get('status', 'unknown')
        if temp_status != 'unknown':
            statuses.append(temp_status)
            
        thermal_status = health.get('thermal_throttle', {}).get('status', 'unknown')
        if thermal_status != 'unknown':
            statuses.append(thermal_status)
            
        power_status = health.get('power', {}).get('status', 'unknown')
        if power_status != 'unknown':
            statuses.append(power_status)
            
        ecc_status = health.get('ecc', {}).get('status', 'unknown')
        if ecc_status != 'unknown':
            statuses.append(ecc_status)
            
        pcie_status = health.get('pcie_health', {}).get('status', 'unknown')
        if pcie_status != 'unknown':
            statuses.append(pcie_status)
            
        fan_status = health.get('fan', {}).get('status', 'unknown')
        if fan_status not in ['unknown', 'not_available']:
            statuses.append(fan_status)
        
        overall = 'healthy'
        if 'critical' in statuses:
            overall = 'critical'
        elif 'warning' in statuses:
            overall = 'warning'
        elif 'throttling' in statuses:
            overall = 'warning'
            
        return {
            'status': overall,
            'details': statuses,
            'message': self._get_status_message(overall)
        }
    
    def _get_status_message(self, status: str) -> str:
        """Get status message"""
        messages = {
            'healthy': 'GPU is running normally',
            'warning': 'GPU has some issues - review details above',
            'critical': 'GPU requires immediate attention',
            'throttling': 'GPU is being throttled due to thermal or power issues'
        }
        return messages.get(status, 'Unknown status')
