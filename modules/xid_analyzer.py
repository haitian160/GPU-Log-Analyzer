import re
from typing import Dict, List, Any

class XIDAnalyzer:
    """XID Error Analyzer - references XID_Errors.pdf"""
    
    XID_CATALOG = {
        1: {
            'name': 'ROBUST_CHANNEL_FIFO_ERROR_FIFO_METHOD',
            'description': 'FIFO channel error - method not supported',
            'severity': 'low',
            'applies_to': [],
            'resolution': 'Contact NVIDIA support',
            'action': 'N/A - Unused'
        },
        8: {
            'name': 'ROBUST_CHANNEL_FIFO_ERROR_IDLE_TIMEOUT',
            'description': 'GPU idle timeout - graphics pipe stalled',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Restart affected application/CUDA process',
            'action': 'RESTART_WORK'
        },
        11: {
            'name': 'ROBUST_CHANNEL_GR_ERROR_MISSING_HW',
            'description': 'Graphics engine error - missing hardware',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Restart application or corrupted push buffer stream',
            'action': 'RESTART_APP/CUDA'
        },
        13: {
            'name': 'ROBUST_CHANNEL_GR_EXCEPTION',
            'description': 'Graphics exception - typically user application fault (out of bounds access)',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Run application in cuda-gdb or Compute Sanitizer memcheck',
            'action': 'CHECK_APP/CUDA'
        },
        14: {
            'name': 'ROBUST_CHANNEL_FAKE_ERROR',
            'description': 'Fake error injected from userspace',
            'severity': 'info',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Ignore or check for injected errors',
            'action': 'IGNORE'
        },
        31: {
            'name': 'ROBUST_CHANNEL_FIFO_ERROR_MMU_ERR_FLT',
            'description': 'MMU page fault - illegal address access',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Run cuda-gdb or memcheck tool',
            'action': 'RESTART_APP/CUDA'
        },
        32: {
            'name': 'ROBUST_CHANNEL_PBDMA_ERROR',
            'description': 'Push buffer DMA error - PCI quality issues',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Check PCIe connection quality',
            'action': 'RESTART_APP/CUDA'
        },
        37: {
            'name': 'DRIVER_FIRMWARE_ERR_UNIMP_FIRMWARE_METHOD',
            'description': 'Driver firmware error - unimplemented method',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Check firmware, contact NVIDIA',
            'action': 'CHECK_FIRMWARE'
        },
        38: {
            'name': 'DRIVER_FIRMWARE_ERR_WATCHDOG_TIMEOUT',
            'description': 'Firmware watchdog timeout',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'GPU may need reset',
            'action': 'RESTART_GPU'
        },
        39: {
            'name': 'COPY_ENGINE_CE0_ERROR',
            'description': 'Copy engine 0 exception',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Restart copy operations',
            'action': 'RESTART_APP'
        },
        40: {
            'name': 'COPY_ENGINE_CE1_ERROR',
            'description': 'Copy engine 1 exception',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Restart copy operations',
            'action': 'RESTART_APP'
        },
        41: {
            'name': 'COPY_ENGINE_CE2_ERROR',
            'description': 'Copy engine 2 exception',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Restart copy operations',
            'action': 'RESTART_APP'
        },
        43: {
            'name': 'ROBUST_CHANNEL_RESETCHANNEL_VERIF_ERROR',
            'description': 'Channel verification error - user app hit fault',
            'severity': 'low',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Usually application error, GPU is healthy',
            'action': 'CHECK_APP'
        },
        44: {
            'name': 'ROBUST_CHANNEL_GR_FAULT_DURING_CTXSW',
            'description': 'Graphics engine fault during context switch',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Restart application',
            'action': 'CHECK_APP'
        },
        45: {
            'name': 'ROBUST_CHANNEL_PREEMPTIVE_REMOVAL',
            'description': 'Preemptive cleanup due to previous errors',
            'severity': 'low',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Normal when shutting down applications',
            'action': 'NO_ACTION'
        },
        46: {
            'name': 'ROBUST_CHANNEL_GPU_TIMEOUT_ERROR',
            'description': 'GPU timeout - processing took too long',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'May indicate heavy workload or GPU hang',
            'action': 'RESET_GPU'
        },
        48: {
            'name': 'ROBUST_CHANNEL_GPU_ECC_DBE',
            'description': 'Double-bit ECC error - uncorrectable GPU memory error',
            'severity': 'critical',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'GPU reset or node reboot required. Check ECC error counts. If SRAM DBE, check thresholds and follow RMA flow.',
            'action': 'WORK_TO_WORK_XID_48'
        },
        49: {
            'name': 'SILENT_RUNNING_CONST_LENGTH_REG_ERROR',
            'description': 'Silent running - constant length register error',
            'severity': 'low',
            'applies_to': [],
            'resolution': 'N/A - Unused',
            'action': 'N/A'
        },
        50: {
            'name': 'SILENT_RUNNING_LEVEL_TRANSITION_DUE_TO_REG_ERROR',
            'description': 'Silent running - level transition error',
            'severity': 'low',
            'applies_to': [],
            'resolution': 'N/A - Unused',
            'action': 'N/A'
        },
        51: {
            'name': 'SILENT_RUNNING_STRESS_TEST_FAILURE',
            'description': 'Silent running - stress test failure',
            'severity': 'low',
            'applies_to': [],
            'resolution': 'N/A - Unused',
            'action': 'N/A'
        },
        52: {
            'name': 'SILENT_RUNNING_SLOW_TEMP_READ',
            'description': 'Silent running - slow temperature reading',
            'severity': 'low',
            'applies_to': [],
            'resolution': 'N/A - Unused',
            'action': 'N/A'
        },
        53: {
            'name': 'SILENT_RUNNING_TEMP_REDUCED_CLOCKING',
            'description': 'Silent running - temperature reduced clocking',
            'severity': 'medium',
            'applies_to': [],
            'resolution': 'Check cooling system',
            'action': 'CHECK_THERMAL'
        },
        54: {
            'name': 'SILENT_RUNNING_AUX_POWER_NEEDS_CLOCKING',
            'description': 'Auxiliary power not connected to GPU board',
            'severity': 'high',
            'applies_to': [],
            'resolution': 'Connect auxiliary power cable to GPU',
            'action': 'CHECK_MECHANICAL'
        },
        55: {
            'name': 'SILENT_RUNNING_TEMP_READ_ERROR',
            'description': 'Silent running - temperature read error',
            'severity': 'medium',
            'applies_to': [],
            'resolution': 'N/A - Unused',
            'action': 'N/A'
        },
        57: {
            'name': 'FB_LINK_TRAINING_FAIL_ERROR',
            'description': 'Framebuffer link training failed',
            'severity': 'high',
            'applies_to': [],
            'resolution': 'Check GPU and motherboard connections',
            'action': 'CHECK_HARDWARE'
        },
        58: {
            'name': 'FB_MEM_ERROR',
            'description': 'Framebuffer memory error',
            'severity': 'critical',
            'applies_to': [],
            'resolution': 'GPU memory hardware failure - may need RMA',
            'action': 'CHECK_HARDWARE'
        },
        62: {
            'name': 'PMU_HALT_ERROR',
            'description': 'PMU micro-controller halt',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'GPU reset required (driver R565+)',
            'action': 'RESET_GPU'
        },
        63: {
            'name': 'INFOROM_MEMORY_RETIREMENT_EVENT',
            'description': 'Memory retirement event - page retired due to ECC',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Normal ECC memory handling - monitor ECC counts',
            'action': 'MONITOR_ECC'
        },
        64: {
            'name': 'INFOROM_MEMORY_RETIREMENT_FAILURE',
            'description': 'Memory retirement failure',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Contact hardware vendor - possible GPU failure',
            'action': 'RESET_GPU'
        },
        74: {
            'name': 'NVLINK_ERROR',
            'description': 'NVLink error - problem with GPU-to-GPU connection',
            'severity': 'high',
            'applies_to': ['A100', 'H100', 'B100'],
            'resolution': 'Check NVLink connections. May indicate hardware failure. Run nvidia-smi nvlink for details.',
            'action': 'WORK_TO_RESET_XID_74'
        },
        79: {
            'name': 'ROBUST_CHANNEL_GPU_HAS_FALLEN_OFF_THE_BUS',
            'description': 'GPU has fallen off the bus - cannot access GPU',
            'severity': 'critical',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Check PCIe link. Review system event logs for PCIe errors. May indicate GPU hardware failure.',
            'action': 'RESET_GPU'
        },
        80: {
            'name': 'PBDMA_PUSH_BUFFER_CRC_MISMATCH',
            'description': 'Push buffer CRC mismatch - corrupted data sent to GPU',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100'],
            'resolution': 'Restart application',
            'action': 'RESTART_APP'
        },
        92: {
            'name': 'EXCESSIVE_SBIT_INTERRUPTS',
            'description': 'Excessive single-bit ECC interrupt rate',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Monitor ECC errors, check GPU health',
            'action': 'MONITOR_ECC'
        },
        93: {
            'name': 'INFOROM_FATAL_LIMIT_EXCEEDED',
            'description': 'InfoROM wear limit exceeded',
            'severity': 'medium',
            'applies_to': [],
            'resolution': 'Clear InfoROM erase limit using nvflash --elsessionclear',
            'action': 'RECOVERY'
        },
        94: {
            'name': 'ROBUST_CHANNEL_CONTAINED_ERROR',
            'description': 'Contained memory error - application must restart',
            'severity': 'medium',
            'applies_to': ['A100', 'H100', 'B100', 'GB200'],
            'resolution': 'Restart the affected application',
            'action': 'RESTART_APP'
        }
    }
    
    def __init__(self, log_content: str):
        self.content = log_content
        
    def analyze(self) -> Dict[str, Any]:
        """Analyze all XID errors in log"""
        xid_errors = self.extract_xid_errors()
        
        analyzed = {
            'total_count': len(xid_errors),
            'errors': [],
            'summary': self._summarize_errors(xid_errors),
            'recommendations': []
        }
        
        for error in xid_errors:
            xid_info = self._parse_xid_error(error)
            if xid_info:
                analyzed['errors'].append(xid_info)
                
        analyzed['recommendations'] = self._generate_recommendations(analyzed)
        
        nvrm_warnings = self.extract_nvrm_warnings()
        if nvrm_warnings:
            analyzed['nvrm_warnings'] = [w['message'] for w in nvrm_warnings]
            analyzed['nvrm_warnings_detail'] = nvrm_warnings
            for warning in nvrm_warnings:
                analyzed['recommendations'].insert(0, f"⚠️ 驱动问题: {warning['message']}")
        
        return analyzed
    
    def extract_nvrm_warnings(self) -> List[Dict]:
        """Extract important NVRM warnings"""
        warnings = []
        
        lines = self.content.split('\n')
        for i, line in enumerate(lines):
            api_mismatch = re.search(r'API mismatch.*?version\s+([0-9.]+)', line, re.IGNORECASE)
            if api_mismatch:
                warnings.append({
                    'line': line.strip(),
                    'line_num': i + 1,
                    'message': f"检测到驱动版本不匹配 (API mismatch)"
                })
            
        return warnings
    
    def extract_xid_errors(self) -> List[str]:
        """Extract XID error lines from log"""
        xid_patterns = [
            r'NVRM:\s+Xid\s*\([^)]+\):\s*\d+',
            r'NVRM.*XID.*\d+',
            r'Xid\s*\(\d+:\d+\):\s*\d+',
        ]
        
        errors = []
        seen = set()
        
        for line in self.content.split('\n'):
            for pattern in xid_patterns:
                if re.search(pattern, line, re.IGNORECASE) and 'r8169' not in line:
                    if line.strip() not in seen:
                        errors.append(line.strip())
                        seen.add(line.strip())
                    break
                    
        return errors
    
    def _parse_xid_error(self, error_line: str) -> Dict[str, Any]:
        """Parse single XID error line"""
        xid_match = re.search(r'Xid\s*[=(]\s*(\d+)', error_line, re.IGNORECASE)
        
        if not xid_match:
            return None
            
        xid_code = int(xid_match.group(1))
        
        info = self.XID_CATALOG.get(xid_code, {
            'name': 'UNKNOWN_XID',
            'description': 'Unknown XID error code',
            'severity': 'unknown',
            'applies_to': [],
            'resolution': 'Contact NVIDIA support for this XID',
            'action': 'INVESTIGATE'
        })
        
        return {
            'code': xid_code,
            'line': error_line,
            'name': info['name'],
            'description': info['description'],
            'severity': info['severity'],
            'resolution': info['resolution'],
            'action': info['action']
        }
    
    def _summarize_errors(self, errors: List[str]) -> Dict[str, int]:
        """Summarize error counts by severity"""
        summary = {
            'critical': 0,
            'high': 0,
            'medium': 0,
            'low': 0,
            'info': 0,
            'unknown': 0
        }
        
        for error in errors:
            xid_match = re.search(r'Xid\s*[=(]\s*(\d+)', error, re.IGNORECASE)
            if xid_match:
                xid_code = int(xid_match.group(1))
                info = self.XID_CATALOG.get(xid_code, {})
                severity = info.get('severity', 'unknown')
                summary[severity] = summary.get(severity, 0) + 1
            else:
                summary['unknown'] += 1
                
        return summary
    
    def _generate_recommendations(self, analyzed: Dict[str, Any]) -> List[str]:
        """Generate overall recommendations based on errors"""
        recommendations = []
        summary = analyzed.get('summary', {})
        
        if summary.get('critical', 0) > 0:
            recommendations.append("⚠️ CRITICAL: Multiple critical errors detected. GPU may need replacement.")
            
        if summary.get('high', 0) > 0:
            recommendations.append("🔴 High severity errors detected. Consider resetting GPU or rebooting system.")
            
        if summary.get('medium', 0) > 0:
            recommendations.append("🟡 Medium severity errors. Monitor GPU health and check for recurring issues.")
            
        if summary.get('low', 0) > 0:
            recommendations.append("ℹ️ Low severity errors detected, mostly informational.")
            
        for error in analyzed.get('errors', []):
            if error.get('code') == 48:
                recommendations.append("💾 ECC Double-bit error detected. Run nvidia-smi -q to check ECC counts.")
            elif error.get('code') == 79:
                recommendations.append("🔌 GPU fallen off bus - check PCIe connection and reseat GPU.")
            elif error.get('code') == 54:
                recommendations.append("🔌 Auxiliary power cable may be disconnected.")
                
        if not recommendations:
            recommendations.append("✅ No XID errors detected in the log.")
            
        return recommendations
