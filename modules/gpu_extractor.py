import re
from typing import Dict, Any, List, Optional

# Per-lane bandwidth (GB/s) for each PCIe generation after line encoding.
# Gen3+ use 128b/130b, Gen6+ use FLIT (1:1).
PCIE_LANE_GBPS = {
    1: 0.250,
    2: 0.500,
    3: 0.985,
    4: 1.969,
    5: 3.938,
    6: 7.563,
    7: 15.125,
}

# "GPU 00000000:19:00.0" style header lines that start a new GPU block
_GPU_HEADER_RE = re.compile(r'^\s*GPU\s+([0-9A-Fa-f]{4,8}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\.\d)\s*$')
_SEPARATOR_RE = re.compile(r'^_{10,}\s*$')


def _parse_nvsmi_tree(section: str) -> Dict[str, Any]:
    """Turn an indented `nvidia-smi -q` block into a nested tree.

    nvidia-smi uses indentation for hierarchy and "Label : Value" for leaves,
    which is far more stable across driver versions than flat regexes.
    """
    root: Dict[str, Any] = {'label': '', 'value': None, 'children': [], 'indent': -1}
    stack: List[Dict[str, Any]] = [root]

    for raw in section.split('\n'):
        line = raw.rstrip('\r')
        if not line.strip():
            continue
        # Skip the "GPU <bus-id>" block header, it is not part of the tree.
        if _GPU_HEADER_RE.match(line):
            continue

        indent = len(line) - len(line.lstrip())
        text = line.strip()

        # A colon means leaf value; otherwise it is a parent label.
        label, sep, value = text.partition(':')
        if sep:
            node: Dict[str, Any] = {
                'label': label.strip(),
                'value': value.strip(),
                'children': [],
                'indent': indent,
            }
        else:
            node = {'label': text, 'value': None, 'children': [], 'indent': indent}

        while len(stack) > 1 and stack[-1]['indent'] >= indent:
            stack.pop()
        stack[-1]['children'].append(node)
        stack.append(node)

    return root


def _tree_find(tree: Dict[str, Any], path: List[str]) -> Optional[Dict[str, Any]]:
    """Find a node by a chain of child labels (case-insensitive)."""
    node = tree
    for label in path:
        found = None
        for child in node['children']:
            if child['label'].lower() == label.lower():
                found = child
                break
        if found is None:
            return None
        node = found
    return node


def _tree_value(tree: Dict[str, Any], *path: str) -> Optional[str]:
    """Get a leaf value by path, or None when absent/empty."""
    node = _tree_find(tree, list(path))
    if node is None or node['value'] is None:
        return None
    value = str(node['value']).strip()
    return value or None


def _tree_first(tree: Dict[str, Any], *candidates: str) -> Optional[str]:
    """Try several full paths in order and return the first value found."""
    for path in candidates:
        value = _tree_value(tree, *path)
        if value is not None:
            return value
    return None


def _to_int(value: Optional[str]) -> Optional[int]:
    """Parse an int out of a nvidia-smi value like '16x' or '918 KB/s'."""
    if value is None:
        return None
    match = re.search(r'-?\d+', str(value).replace(',', ''))
    if not match:
        return None
    try:
        return int(match.group(0))
    except ValueError:
        return None


def _strip_unit(value: Optional[str]) -> Optional[str]:
    """Drop a trailing unit ('143771 MiB' -> '143771') to keep values numeric."""
    if value is None:
        return None
    match = re.match(r'^\s*(-?[\d.]+)', str(value))
    return match.group(1) if match else str(value).strip()


class GPUExtractor:
    """Extract GPU hardware information from log"""

    def __init__(self, log_content: str):
        self.content = log_content
        self.lines = log_content.split('\n')
        self._sections: Optional[List[str]] = None

    def extract_all(self) -> Dict[str, Any]:
        """Extract all GPU information"""
        gpu_count = self._get_gpu_count()
        gpus = self._extract_all_gpus(gpu_count)

        return {
            'gpu_count': gpu_count,
            'gpus': gpus,
            'driver': self.extract_driver_info(),
            'host_info': self.extract_host_info()
        }

    def _get_gpu_count(self) -> int:
        """Get number of GPUs from log"""
        match = re.search(r'Attached GPUs\s*:\s*(\d+)', self.content)
        return int(match.group(1)) if match else 1

    def _extract_all_gpus(self, count: int) -> List[Dict[str, Any]]:
        """Extract information for all GPUs"""
        gpus = []

        for i in range(count):
            gpu_info = self._extract_single_gpu(i)
            if gpu_info:
                gpus.append(gpu_info)

        if not gpus:
            gpus.append(self._extract_single_gpu(0))

        return gpus

    def _extract_single_gpu(self, gpu_index: int) -> Dict[str, Any]:
        """Extract information for a single GPU"""
        section = self._get_gpu_section(gpu_index)

        return {
            'index': gpu_index,
            'bus_id': self._get_section_bus_id(section),
            'basic_info': self._extract_basic_info_from_section(section),
            'memory': self._extract_memory_info_from_section(section),
            'pci_info': self._extract_pci_info_from_section(section),
            'pcie_link': self._extract_pcie_link_from_section(section),
            'compute': self._extract_compute_info_from_section(section),
            'thermal': self._extract_thermal_info_from_section(section),
            'power': self._extract_power_info_from_section(section),
            'ecc': self._extract_ecc_info_from_section(section),
        }

    @staticmethod
    def _get_section_bus_id(section: str) -> Optional[str]:
        """Bus ID from the GPU block header line"""
        match = _GPU_HEADER_RE.match(section.split('\n', 1)[0])
        return match.group(1) if match else None

    def _get_nvsmi_block(self) -> str:
        """Return the raw text of the NVSMI LOG block"""
        match = re.search(
            r'=+\s*NVSMI LOG\s*=+\s*\n(.*?)(?=\n_{5,}|\Z)',
            self.content,
            re.DOTALL
        )
        return match.group(1) if match else self.content

    def _get_gpu_sections(self) -> List[str]:
        """Split the NVSMI LOG block into one text block per GPU"""
        if self._sections is not None:
            return self._sections

        block = self._get_nvsmi_block()
        blocks: List[str] = []
        current: List[str] = []

        for line in block.split('\n'):
            if _SEPARATOR_RE.match(line):
                if current:
                    blocks.append('\n'.join(current))
                    current = []
                continue

            if _GPU_HEADER_RE.match(line):
                if current:
                    blocks.append('\n'.join(current))
                current = [line]
                continue

            if current:
                current.append(line)

        if current:
            blocks.append('\n'.join(current))

        # A log with no per-GPU headers: treat the whole block as one GPU.
        self._sections = blocks if blocks else [block]
        return self._sections

    def _get_gpu_section(self, gpu_index: int) -> str:
        """Extract section for a specific GPU"""
        sections = self._get_gpu_sections()

        if gpu_index < len(sections):
            return sections[gpu_index]

        return sections[0] if sections else self.content

    def _extract_basic_info_from_section(self, section: str) -> Dict[str, str]:
        """Extract basic GPU info from section"""
        tree = _parse_nvsmi_tree(section)
        info = {}

        for key, label in (
            ('product_name', 'Product Name'),
            ('product_brand', 'Product Brand'),
            ('product_architecture', 'Product Architecture'),
            ('serial_number', 'Serial Number'),
            ('gpu_uuid', 'GPU UUID'),
            ('gpu_pdi', 'GPU PDI'),
            ('vbios_version', 'VBIOS Version'),
            ('minor_number', 'Minor Number'),
            ('multi_gpu_board', 'MultiGPU Board'),
            ('board_id', 'Board ID'),
            ('board_part_number', 'Board Part Number'),
            ('gpu_part_number', 'GPU Part Number'),
            ('fru_part_number', 'FRU Part Number'),
            ('gsp_firmware_version', 'GSP Firmware Version'),
            ('persistence_mode', 'Persistence Mode'),
            ('mig_mode', 'MIG Mode'),
        ):
            value = _tree_value(tree, label)
            if value and key not in info:
                info[key] = value

        return info

    def _extract_memory_info_from_section(self, section: str) -> Dict[str, Any]:
        """Extract memory information from section"""
        tree = _parse_nvsmi_tree(section)
        memory = {}

        for key, prefix in (('total', 'FB Memory Usage'), ('used', 'FB Memory Usage'), ('free', 'FB Memory Usage')):
            value = _tree_value(tree, prefix, key.title())
            if value is not None:
                memory[key] = _strip_unit(value)

        for key in ('total', 'used', 'free'):
            value = _tree_value(tree, 'BAR1 Memory Usage', key.title())
            if value is not None:
                memory[f'bar1_{key}'] = _strip_unit(value)

        return memory

    def _extract_pci_info_from_section(self, section: str) -> Dict[str, str]:
        """Extract PCI identification information from section"""
        tree = _parse_nvsmi_tree(section)
        pci = {}

        for key, label in (
            ('bus', 'Bus'),
            ('device', 'Device'),
            ('domain', 'Domain'),
            ('base_classcode', 'Base Classcode'),
            ('sub_classcode', 'Sub Classcode'),
            ('device_id', 'Device Id'),
            ('bus_id', 'Bus Id'),
            ('sub_system_id', 'Sub System Id'),
        ):
            value = _tree_value(tree, 'PCI', label)
            if value is None:
                value = _tree_value(tree, label)
            if value is not None:
                pci[key] = value

        return pci

    def _extract_pcie_link_from_section(self, section: str) -> Dict[str, Any]:
        """Extract PCIe link speed / width state and derive the bandwidth"""
        tree = _parse_nvsmi_tree(section)
        link: Dict[str, Any] = {}

        gen_paths = {
            'pcie_gen_max': ('Max',),
            'pcie_gen_current': ('Current',),
            'pcie_gen_device_current': ('Device Current',),
            'pcie_gen_device_max': ('Device Max',),
            'pcie_gen_host_max': ('Host Max',),
        }
        for key, leaf in gen_paths.items():
            value = _tree_value(tree, 'PCI', 'GPU Link Info', 'PCIe Generation', *leaf)
            if value is not None:
                link[key] = value

        width_paths = {
            'link_width_max': ('Max',),
            'link_width_current': ('Current',),
        }
        for key, leaf in width_paths.items():
            value = _tree_value(tree, 'PCI', 'GPU Link Info', 'Link Width', *leaf)
            if value is not None:
                link[key] = value

        for key, label in (
            ('replays_since_reset', 'Replays Since Reset'),
            ('replay_rollovers', 'Replay Number Rollovers'),
            ('tx_throughput', 'Tx Throughput'),
            ('rx_throughput', 'Rx Throughput'),
        ):
            value = _tree_value(tree, 'PCI', label)
            if value is not None:
                link[key] = value

        link.update(self._derive_pcie_link_metrics(link))
        return link

    @staticmethod
    def _derive_pcie_link_metrics(link: Dict[str, Any]) -> Dict[str, Any]:
        """Compute theoretical bandwidth and evaluate link health"""
        derived: Dict[str, Any] = {}

        gen_current = _to_int(link.get('pcie_gen_current'))
        width_current = _to_int(link.get('link_width_current'))
        gen_max = _to_int(link.get('pcie_gen_max'))
        width_max = _to_int(link.get('link_width_max'))

        if gen_current and width_current:
            lane_gbps = PCIE_LANE_GBPS.get(gen_current)
            if lane_gbps:
                bandwidth = lane_gbps * width_current
                derived['current_bandwidth_gbps'] = round(bandwidth, 2)
                derived['current_bandwidth_text'] = f'{bandwidth:.1f} GB/s'

        if gen_max and width_max:
            lane_gbps = PCIE_LANE_GBPS.get(gen_max)
            if lane_gbps:
                derived['max_bandwidth_gbps'] = round(lane_gbps * width_max, 2)
                derived['max_bandwidth_text'] = f'{lane_gbps * width_max:.1f} GB/s'

        degraded = []
        if gen_max and gen_current and gen_current < gen_max:
            degraded.append(f'代际降级 Gen{gen_max} -> Gen{gen_current}')
        if width_max and width_current and width_current < width_max:
            degraded.append(f'宽度降级 {width_max}x -> {width_current}x')
        derived['degraded'] = bool(degraded)
        derived['degraded_reasons'] = degraded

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
        if degraded and status == 'normal':
            status = 'warning'

        derived['status'] = status
        return derived

    def _extract_compute_info_from_section(self, section: str) -> Dict[str, Any]:
        """Extract compute capabilities from section"""
        tree = _parse_nvsmi_tree(section)
        compute = {}

        for key, label in (
            ('compute_mode', 'Compute Mode'),
            ('utilization_gpu', 'GPU'),
            ('utilization_memory', 'Memory'),
            ('utilization_encoder', 'Encoder'),
            ('utilization_decoder', 'Decoder'),
            ('utilization_jpeg', 'JPEG'),
            ('utilization_ofa', 'OFA'),
            ('performance_state', 'Performance State'),
        ):
            path = ('Utilization', label) if label in (
                'GPU', 'Memory', 'Encoder', 'Decoder', 'JPEG', 'OFA'
            ) else (label,)
            value = _tree_value(tree, *path)
            if value is not None:
                compute[key] = value

        return compute

    def _extract_thermal_info_from_section(self, section: str) -> Dict[str, Any]:
        """Extract thermal info from section"""
        tree = _parse_nvsmi_tree(section)
        thermal = {}

        for key, label in (
            ('current_temp', 'GPU Current Temp'),
            ('shutdown_temp', 'GPU Shutdown Temp'),
            ('slowdown_temp', 'GPU Slowdown Temp'),
            ('max_operating_temp', 'GPU Max Operating Temp'),
            ('memory_temp', 'Memory Current Temp'),
        ):
            value = _tree_value(tree, 'Temperature', label)
            if value is None:
                value = _tree_value(tree, label)
            if value is not None:
                thermal[key] = _to_int(value) if re.fullmatch(r'\s*-?\d+\s*C?\s*', value) else value

        # Newer drivers report "<name> T.Limit Temp"; negative values are
        # relative/sentinel data and must not be used as absolute thresholds.
        for key, label in (
            ('t_limit_temp', 'GPU T.Limit Temp'),
            ('shutdown_t_limit_temp', 'GPU Shutdown T.Limit Temp'),
            ('slowdown_t_limit_temp', 'GPU Slowdown T.Limit Temp'),
            ('max_operating_t_limit_temp', 'GPU Max Operating T.Limit Temp'),
        ):
            value = _tree_value(tree, 'Temperature', label)
            if value is not None:
                thermal[key] = value

        for key, candidate in (
            ('slowdown_temp', ('slowdown_temp', 'slowdown_t_limit_temp')),
            ('shutdown_temp', ('shutdown_temp', 'shutdown_t_limit_temp')),
            ('max_operating_temp', ('max_operating_temp', 'max_operating_t_limit_temp')),
        ):
            for source in candidate:
                value = thermal.get(source)
                number = _to_int(value)
                if number is not None and number > 0:
                    thermal[key] = number
                    break

        fan = _tree_value(tree, 'Fan Speed')
        if fan is not None:
            thermal['fan_speed'] = fan

        for key, label in (
            ('hw_thermal_slowdown', 'HW Thermal Slowdown'),
            ('sw_thermal_slowdown', 'SW Thermal Slowdown'),
            ('hw_power_brake', 'HW Power Brake Slowdown'),
            ('sw_power_cap', 'SW Power Cap'),
            ('hw_slowdown', 'HW Slowdown'),
            ('sync_boost', 'Sync Boost'),
            ('idle', 'Idle'),
        ):
            value = _tree_value(tree, 'Clocks Event Reasons', label)
            if value is None:
                value = _tree_value(tree, label)
            if value is not None:
                thermal[key] = value

        return thermal

    def _extract_power_info_from_section(self, section: str) -> Dict[str, Any]:
        """Extract power info from section"""
        tree = _parse_nvsmi_tree(section)
        power = {}

        for key, candidates in (
            ('power_draw', (('GPU Power Readings', 'Average Power Draw'), ('Power Draw',))),
            ('instantaneous_power_draw', (('GPU Power Readings', 'Instantaneous Power Draw'),)),
            ('power_limit', (('GPU Power Readings', 'Current Power Limit'), ('Power Limit',))),
            ('requested_power_limit', (('GPU Power Readings', 'Requested Power Limit'),)),
            ('default_power_limit', (('GPU Power Readings', 'Default Power Limit'),)),
        ):
            value = _tree_first(tree, *candidates)
            if value is not None:
                power[key] = _strip_unit(value)

        return power

    def _extract_ecc_info_from_section(self, section: str) -> Dict[str, Any]:
        """Extract ECC mode, error counters, retired pages and remapped rows"""
        tree = _parse_nvsmi_tree(section)
        ecc: Dict[str, Any] = {}

        mode_current = _tree_value(tree, 'ECC Mode', 'Current')
        mode_pending = _tree_value(tree, 'ECC Mode', 'Pending')
        if mode_current is not None:
            ecc['mode_current'] = mode_current
        if mode_pending is not None:
            ecc['mode_pending'] = mode_pending

        counters = (
            'SRAM Correctable',
            'SRAM Uncorrectable Parity',
            'SRAM Uncorrectable SEC-DED',
            'DRAM Correctable',
            'DRAM Uncorrectable',
        )
        keys = (
            'sram_correctable',
            'sram_uncorrectable_parity',
            'sram_uncorrectable_sec_ded',
            'dram_correctable',
            'dram_uncorrectable',
        )

        # Ampere/Hopper+ layout: ECC Errors -> Volatile / Aggregate
        volatile = {}
        aggregate = {}
        for key, label in zip(keys, counters):
            value = _tree_value(tree, 'ECC Errors', 'Volatile', label)
            if value is not None:
                volatile[key] = value
            value = _tree_value(tree, 'ECC Errors', 'Aggregate', label)
            if value is not None:
                aggregate[key] = value

        # Volta/Turing layout: ECC Errors -> Correctable/Uncorrectable -> Single/Double Bit
        legacy_units: Dict[str, Any] = {}
        if not volatile:
            volatile, units = self._extract_legacy_ecc(tree, aggregate=False)
            legacy_units.update(units)
        if not aggregate:
            aggregate, units = self._extract_legacy_ecc(tree, aggregate=True)
            legacy_units.update(units)
        if legacy_units:
            ecc['legacy_units'] = legacy_units

        if volatile:
            ecc['volatile'] = volatile
        if aggregate:
            ecc['aggregate'] = aggregate

        sources = {}
        for key, label in (
            ('sram_l2', 'SRAM L2'),
            ('sram_sm', 'SRAM SM'),
            ('sram_microcontroller', 'SRAM Microcontroller'),
            ('sram_pcie', 'SRAM PCIE'),
            ('sram_other', 'SRAM Other'),
        ):
            value = _tree_value(tree, 'ECC Errors', 'Aggregate Uncorrectable SRAM Sources', label)
            if value is not None:
                sources[key] = value
        if sources:
            ecc['aggregate_uncorrectable_sram_sources'] = sources

        threshold = _tree_value(tree, 'ECC Errors', 'Aggregate', 'SRAM Threshold Exceeded')
        if threshold is not None:
            ecc['sram_threshold_exceeded'] = threshold

        for key, label in (
            ('channel_repair_pending', 'Channel Repair Pending'),
            ('tpc_repair_pending', 'TPC Repair Pending'),
        ):
            value = _tree_value(tree, 'ECC Errors', label)
            if value is not None:
                ecc[key] = value

        retired = {}
        for key, label in (
            ('single_bit_ecc', 'Single Bit ECC'),
            ('double_bit_ecc', 'Double Bit ECC'),
            ('pending_page_blacklist', 'Pending Page Blacklist'),
        ):
            value = _tree_value(tree, 'Retired Pages', label)
            if value is not None:
                retired[key] = value
        if retired:
            ecc['retired_pages'] = retired

        remapped = {}
        for key, label in (
            ('correctable_error', 'Correctable Error'),
            ('uncorrectable_error', 'Uncorrectable Error'),
            ('correctable', 'Correctable'),
            ('uncorrectable', 'Uncorrectable'),
            ('pending', 'Pending'),
            ('remapping_failure_occurred', 'Remapping Failure Occurred'),
        ):
            value = _tree_value(tree, 'Remapped Rows', label)
            if value is not None:
                remapped[key] = value
        if remapped:
            ecc['remapped_rows'] = remapped

        # Legacy aliases kept for the existing UI/status logic.
        dram_correctable = volatile.get('dram_correctable')
        dram_uncorrectable = volatile.get('dram_uncorrectable')
        if dram_correctable is not None:
            ecc['device_memory_sbe'] = dram_correctable
        if dram_uncorrectable is not None:
            ecc['device_memory_dbe'] = dram_uncorrectable

        ecc.update(self._derive_ecc_metrics(ecc))
        return ecc

    @staticmethod
    def _extract_legacy_ecc(tree: Dict[str, Any], aggregate: bool = False):
        """Volta/Turing: ECC Errors -> Correctable -> Single Bit -> <unit>

        Returns (counters in modern vocabulary, per-unit detail).
        """
        prefix = ('ECC Errors', 'Aggregate') if aggregate else ('ECC Errors',)
        unit_keys = {
            'Device Memory': 'device_memory',
            'Register File': 'register_file',
            'L1 Cache': 'l1_cache',
            'L2 Cache': 'l2_cache',
            'Texture Memory': 'texture_memory',
        }

        buckets = {}
        for group, bit in (('correctable', 'Single Bit'), ('uncorrectable', 'Double Bit')):
            for label, key in unit_keys.items():
                value = _tree_value(tree, *prefix, 'Uncorrectable' if group == 'uncorrectable' else 'Correctable', bit, label)
                if value is None and bit == 'Double Bit':
                    value = _tree_value(tree, *prefix, 'Correctable', 'Double Bit (FMA)', label)
                if value is not None:
                    buckets.setdefault(group, {})[key] = value

        counters: Dict[str, str] = {}
        if 'device_memory' in buckets.get('correctable', {}):
            counters['dram_correctable'] = buckets['correctable']['device_memory']
        if 'device_memory' in buckets.get('uncorrectable', {}):
            counters['dram_uncorrectable'] = buckets['uncorrectable']['device_memory']

        return counters, buckets

    @staticmethod
    def _derive_ecc_metrics(ecc: Dict[str, Any]) -> Dict[str, Any]:
        """Sum counters and decide the ECC health status"""
        derived: Dict[str, Any] = {}

        volatile = ecc.get('volatile', {})
        aggregate = ecc.get('aggregate', {})

        correctable_keys = ('sram_correctable', 'dram_correctable')
        uncorrectable_keys = (
            'sram_uncorrectable_parity',
            'sram_uncorrectable_sec_ded',
            'dram_uncorrectable',
        )

        def _sum(bucket, keys):
            total = 0
            for key in keys:
                number = _to_int(bucket.get(key))
                if number:
                    total += number
            return total

        derived['volatile_correctable_total'] = _sum(volatile, correctable_keys)
        derived['volatile_uncorrectable_total'] = _sum(volatile, uncorrectable_keys)
        derived['aggregate_correctable_total'] = _sum(aggregate, correctable_keys)
        derived['aggregate_uncorrectable_total'] = _sum(aggregate, uncorrectable_keys)

        status = 'normal'
        detail = []

        aggregate_uncorrectable = derived['aggregate_uncorrectable_total']
        aggregate_correctable = derived['aggregate_correctable_total']
        retired = ecc.get('retired_pages', {})
        remapped = ecc.get('remapped_rows', {})

        if aggregate_uncorrectable > 0:
            status = 'critical'
            detail.append(f'不可纠正错误 {aggregate_uncorrectable} 次')
        elif derived['volatile_uncorrectable_total'] > 0:
            status = 'critical'
            detail.append(f'当前不可纠正错误 {derived["volatile_uncorrectable_total"]} 次')

        if aggregate_correctable > 0:
            if status == 'normal':
                status = 'warning'
            detail.append(f'可纠正错误 {aggregate_correctable} 次')

        if str(ecc.get('sram_threshold_exceeded', 'No')).lower() == 'yes':
            status = 'critical'
            detail.append('SRAM 错误超过阈值')

        double_bit = _to_int(retired.get('double_bit_ecc'))
        if double_bit:
            status = 'critical'
            detail.append(f'已退役双bit错误页 {double_bit}')
        elif _to_int(retired.get('single_bit_ecc')):
            if status == 'normal':
                status = 'warning'
            detail.append(f'已退役单bit错误页 {retired["single_bit_ecc"]}')

        remap_uncorrectable = _to_int(remapped.get('uncorrectable_error', remapped.get('uncorrectable')))
        if remap_uncorrectable:
            status = 'critical'
            detail.append(f'不可纠正行重映射 {remap_uncorrectable}')
        elif _to_int(remapped.get('correctable_error', remapped.get('correctable'))):
            if status == 'normal':
                status = 'warning'

        if str(remapped.get('remapping_failure_occurred', 'No')).lower() == 'yes':
            status = 'critical'
            detail.append('行重映射失败')

        derived['status'] = status
        derived['detail'] = detail
        return derived

    def extract_host_info(self) -> Dict[str, str]:
        """Extract host system information"""
        info = {}

        # Kernel version
        kernel_match = re.search(r'Linux version (\S+)', self.content)
        if kernel_match:
            info['kernel_version'] = kernel_match.group(1).strip()

        # OS name and version
        os_match = re.search(r'(Ubuntu|Debian|CentOS|Red Hat|Fedora|OpenSUSE|SUSE|Gentoo)(?: Linux)? release ([\d.]+)', self.content)
        if os_match:
            info['os_name'] = os_match.group(1).strip()
            info['os_version'] = os_match.group(2).strip()
        else:
            os_name_match = re.search(r'(Ubuntu|Debian|CentOS|Red Hat|Fedora|OpenSUSE|SUSE|Gentoo)', self.content)
            if os_name_match:
                info['os_name'] = os_name_match.group(1).strip()

        # Hostname
        hostname_match = re.search(r'uname:\s+Linux\s+(\S+)', self.content)
        if hostname_match:
            info['hostname'] = hostname_match.group(1).strip()

        # CPU info
        cpu_match = re.search(r'Intel.*?Core.*?i[0-9]-([0-9]+[A-Z]?[0-9]+[A-Z]?)\s+CPU', self.content)
        if cpu_match:
            info['cpu_model'] = f"Intel Core i{cpu_match.group(1)}"

        # DMIDECODE - System Information
        dmidecode_match = re.search(r'System Information\n.*?Manufacturer:\s*(.+?)\n.*?Product Name:\s*(.+?)\n.*?Serial Number:\s*(.+?)(?:\n|$)', self.content, re.DOTALL)
        if dmidecode_match:
            info['system_manufacturer'] = dmidecode_match.group(1).strip()
            info['system_product'] = dmidecode_match.group(2).strip()
            system_serial = dmidecode_match.group(3).strip()
            if system_serial and system_serial != 'Not Applicable' and system_serial != 'None':
                info['system_serial'] = system_serial

        # BIOS info
        bios_vendor = re.search(r'BIOS Vendor\s*:\s*(.+)', self.content)
        if bios_vendor:
            info['bios_vendor'] = bios_vendor.group(1).strip()

        bios_v = re.search(r'BIOS Version\s*:\s*(.+)', self.content)
        if bios_v:
            info['bios_version'] = bios_v.group(1).strip()

        # Machine type
        machine_match = re.search(r'Machine type:\s*(.+)', self.content)
        if machine_match:
            info['machine_type'] = machine_match.group(1).strip()

        cpu_match = re.search(r'cpu model\s*:\s*(.+)', self.content, re.IGNORECASE)
        if cpu_match:
            info['cpu_model'] = cpu_match.group(1).strip()

        return info

    def _whole_content_tree(self) -> Dict[str, Any]:
        """Tree built from the first GPU block, used by the legacy helpers"""
        return _parse_nvsmi_tree(self._get_gpu_section(0))

    def extract_basic_info(self) -> Dict[str, str]:
        """Extract basic GPU info (first GPU)"""
        return self._extract_basic_info_from_section(self._get_gpu_section(0))

    def extract_memory_info(self) -> Dict[str, Any]:
        """Extract memory information (first GPU)"""
        return self._extract_memory_info_from_section(self._get_gpu_section(0))

    def extract_pci_info(self) -> Dict[str, str]:
        """Extract PCI information (first GPU)"""
        return self._extract_pci_info_from_section(self._get_gpu_section(0))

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
        """Extract compute capabilities (first GPU)"""
        return self._extract_compute_info_from_section(self._get_gpu_section(0))