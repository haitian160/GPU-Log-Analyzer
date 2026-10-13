from typing import Dict, Any, List

from modules.gpu_extractor import GPUExtractor, _to_int


class HealthChecker:
    """GPU Health Status Checker"""

    def __init__(self, log_content: str):
        self.content = log_content
        self._extractor: GPUExtractor = None

    @property
    def gpus(self) -> List[Dict[str, Any]]:
        """Per-GPU data extracted once and reused by every check"""
        if self._extractor is None:
            try:
                self._extractor = GPUExtractor(self.content).extract_all().get('gpus', [])
            except Exception:
                self._extractor = []
        return self._extractor

    def check_health(self) -> Dict[str, Any]:
        """Perform comprehensive health check"""
        health = {
            'temperature': self._check_temperature(),
            'thermal_throttle': self._check_thermal_throttle(),
            'power': self._check_power(),
            'ecc': self._check_ecc(),
            'performance': self._check_performance_state(),
            'pcie_health': self._check_pcie_health(),
            'fan': self._check_fan(),
        }
        health['overall_status'] = self._determine_overall_status(health)
        return health

    @staticmethod
    def _worst_status(items: List[Dict[str, Any]], include: tuple = ('critical', 'warning', 'throttling')) -> str:
        """Aggregate per-GPU statuses into the worst one"""
        statuses = [i.get('status', 'unknown') for i in items]
        for level in include:
            if level in statuses:
                return level
        if 'unknown' in statuses:
            return 'unknown'
        return 'normal'

    def _check_temperature(self) -> Dict[str, Any]:
        """Check temperature status across all GPUs"""
        temp_data: Dict[str, Any] = {}
        per_gpu = []

        for gpu in self.gpus:
            thermal = gpu.get('thermal', {}) or {}
            item: Dict[str, Any] = {}
            for key in ('current', 'shutdown', 'slowdown', 'max_operating', 'memory_temp'):
                source = {'current': 'current_temp', 'shutdown': 'shutdown_temp',
                          'slowdown': 'slowdown_temp', 'max_operating': 'max_operating_temp',
                          'memory_temp': 'memory_temp'}[key]
                value = thermal.get(source)
                if value is not None:
                    item[key] = value

            status = 'unknown'
            current = _to_int(item.get('current'))
            threshold = _to_int(item.get('slowdown')) or _to_int(item.get('max_operating'))
            item['threshold'] = threshold
            if current is not None and threshold and threshold > 0:
                if current >= threshold:
                    status = 'critical'
                elif current >= threshold - 10:
                    status = 'warning'
                else:
                    status = 'normal'

            item['status'] = status
            item['bus_id'] = gpu.get('bus_id') or f"GPU{gpu.get('index', '?')}"
            per_gpu.append(item)

        temp_data['per_gpu'] = per_gpu
        temp_data['status'] = self._worst_status(per_gpu)
        if per_gpu:
            temp_data['current'] = per_gpu[0].get('current', 'N/A')
            temp_data['slowdown'] = per_gpu[0].get('slowdown', 'N/A')
        return temp_data

    def _check_thermal_throttle(self) -> Dict[str, Any]:
        """Check thermal throttle status across all GPUs"""
        per_gpu = []

        for gpu in self.gpus:
            thermal = gpu.get('thermal', {}) or {}
            reasons = {
                key: thermal[key]
                for key in ('hw_thermal_slowdown', 'sw_thermal_slowdown', 'hw_power_brake')
                if thermal.get(key)
            }
            is_throttling = any(
                str(v).strip().lower() == 'active'
                for v in reasons.values()
            )
            item: Dict[str, Any] = {
                **reasons,
                'status': 'throttling' if is_throttling else 'normal',
                'bus_id': gpu.get('bus_id') or f"GPU{gpu.get('index', '?')}",
            }
            per_gpu.append(item)

        result: Dict[str, Any] = {'per_gpu': per_gpu}
        result['status'] = self._worst_status(per_gpu, include=('throttling', 'warning', 'critical'))
        if per_gpu:
            result.update({k: v for k, v in per_gpu[0].items() if k not in ('status', 'bus_id')})
        return result

    def _check_power(self) -> Dict[str, Any]:
        """Check power status across all GPUs"""
        per_gpu = []

        for gpu in self.gpus:
            power = gpu.get('power', {}) or {}
            item: Dict[str, Any] = dict(power)

            status = 'unknown'
            draw = _to_int(power.get('power_draw'))
            limit = _to_int(power.get('power_limit'))
            if draw is not None and limit:
                if draw > limit * 0.95:
                    status = 'critical'
                elif draw > limit * 0.8:
                    status = 'warning'
                else:
                    status = 'normal'

            item['status'] = status
            item['bus_id'] = gpu.get('bus_id') or f"GPU{gpu.get('index', '?')}"
            per_gpu.append(item)

        result: Dict[str, Any] = {'per_gpu': per_gpu}
        result['status'] = self._worst_status(per_gpu)
        if per_gpu:
            result.update({k: v for k, v in per_gpu[0].items() if k not in ('status', 'bus_id')})
        return result

    def _check_ecc(self) -> Dict[str, Any]:
        """Check ECC error status across all GPUs"""
        per_gpu = []

        for gpu in self.gpus:
            ecc = gpu.get('ecc', {}) or {}
            item: Dict[str, Any] = dict(ecc)
            item['bus_id'] = gpu.get('bus_id') or f"GPU{gpu.get('index', '?')}"

            # The extractor already computes a status when counters are present.
            if 'status' in ecc:
                item['status'] = ecc['status']
            else:
                item['status'] = 'unknown'

            mode = str(ecc.get('mode_current', '')).lower()
            if mode == 'disabled':
                item['status'] = 'warning'
                item['detail'] = list(ecc.get('detail', [])) + ['ECC 未启用']

            per_gpu.append(item)

        result: Dict[str, Any] = {'per_gpu': per_gpu}
        result['status'] = self._worst_status(per_gpu)

        gpus_with_ecc = [i for i in per_gpu if i.get('volatile') or i.get('aggregate')]
        if gpus_with_ecc:
            result['aggregate_correctable_total'] = sum(
                _to_int(i.get('aggregate_correctable_total')) or 0 for i in gpus_with_ecc
            )
            result['aggregate_uncorrectable_total'] = sum(
                _to_int(i.get('aggregate_uncorrectable_total')) or 0 for i in gpus_with_ecc
            )
            result['errors'] = [
                f"{i['bus_id']}: {d}"
                for i in per_gpu for d in i.get('detail', [])
            ]
        else:
            result['status'] = 'unknown'

        return result

    def _check_performance_state(self) -> Dict[str, Any]:
        """Check performance state"""
        states = [gpu.get('compute', {}).get('performance_state') for gpu in self.gpus]
        states = [s for s in states if s]
        result: Dict[str, Any] = {'states': states}

        if not states:
            result['status'] = 'unknown'
            return result

        result['state'] = states[0]
        status = 'normal'
        for state in states:
            if state in ('P0', 'P1', 'P2'):
                status = 'high_performance'
            elif state in ('P8', 'P9'):
                status = 'idle'
            elif state in ('P3', 'P4'):
                status = 'low_power'
        result['status'] = status
        return result

    def _check_pcie_health(self) -> Dict[str, Any]:
        """Check PCIe link health (speed/width downgrade + replay counters)"""
        per_gpu = []

        for gpu in self.gpus:
            link = gpu.get('pcie_link', {}) or {}
            item: Dict[str, Any] = dict(link)
            item['bus_id'] = gpu.get('bus_id') or f"GPU{gpu.get('index', '?')}"

            status = link.get('status')
            if status is None:
                replays = _to_int(link.get('replays_since_reset'))
                rollovers = _to_int(link.get('replay_rollovers'))
                status = 'normal'
                if rollovers and rollovers > 0:
                    status = 'critical'
                elif replays is not None:
                    if replays > 1000:
                        status = 'critical'
                    elif replays > 100:
                        status = 'warning'
                if link.get('degraded') and status == 'normal':
                    status = 'warning'

            item['status'] = status
            per_gpu.append(item)

        result: Dict[str, Any] = {'per_gpu': per_gpu}
        if per_gpu:
            result['status'] = self._worst_status(per_gpu)
            result.update({k: v for k, v in per_gpu[0].items() if k not in ('status', 'bus_id')})
            degraded = [
                f"{i['bus_id']}: {', '.join(i.get('degraded_reasons', []))}"
                for i in per_gpu if i.get('degraded_reasons')
            ]
            if degraded:
                result['degraded_gpus'] = degraded
            rollback = [
                i['bus_id'] for i in per_gpu
                if (_to_int(i.get('replay_rollovers')) or 0) > 0
            ]
            if rollback:
                result['replay_rollover_gpus'] = rollback
        else:
            result['status'] = 'unknown'

        return result

    def _check_fan(self) -> Dict[str, Any]:
        """Check fan status"""
        per_gpu = []

        for gpu in self.gpus:
            speed = (gpu.get('thermal', {}) or {}).get('fan_speed')
            item: Dict[str, Any] = {'bus_id': gpu.get('bus_id') or f"GPU{gpu.get('index', '?')}"}
            if speed is not None:
                item['speed'] = speed

            number = _to_int(speed)
            if speed is None:
                item['status'] = 'unknown'
            elif str(speed).strip().upper() == 'N/A':
                item['status'] = 'not_available'
            elif number == 0:
                item['status'] = 'critical'
            elif number < 30:
                item['status'] = 'warning'
            else:
                item['status'] = 'normal'

            per_gpu.append(item)

        result: Dict[str, Any] = {'per_gpu': per_gpu}
        result['status'] = self._worst_status(per_gpu)
        if per_gpu:
            result['speed'] = per_gpu[0].get('speed', 'N/A')
        return result

    def _determine_overall_status(self, health: Dict[str, Any] = None) -> Dict[str, Any]:
        """Determine overall health status"""
        if health is None:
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
        for section in ('temperature', 'thermal_throttle', 'power', 'ecc', 'pcie_health', 'fan'):
            status = health.get(section, {}).get('status', 'unknown')
            if status not in ('unknown', 'not_available'):
                statuses.append(status)

        overall = 'healthy'
        if 'critical' in statuses:
            overall = 'critical'
        elif 'warning' in statuses or 'throttling' in statuses:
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