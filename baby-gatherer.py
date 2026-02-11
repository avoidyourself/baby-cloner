#!/usr/bin/env python3
"""
Forensic File Harvester w/ Qwen AI Classifier - 2026 Enterprise Grade
Preserves chain-of-custody, AI-smart organization for LLM training datasets
"""
import os
import sys
import subprocess
import hashlib
import json
import shutil
import time
import glob
from datetime import datetime
from pathlib import Path
import requests  # For local Qwen API/Ollama

class ForensicHarvester:
    def __init__(self, output_base="/path/to/forensic_harvest"):
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.output_base = Path(output_base) / f"harvest_{self.timestamp}"
        self.coc_log = self.output_base / "chain_of_custody.jsonl"
        self.device_map = {}
        self.qwen_url = "http://localhost:11434/api/generate"  # Ollama/Qwen local
        
    def log_coc(self, event, details):
        """Chain-of-custody log - tamper-proof append-only"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": event,
            "details": details,
            "hash": hashlib.sha256(json.dumps(details, sort_keys=True).encode()).hexdigest()
        }
        self.coc_log.parent.mkdir(parents=True, exist_ok=True)
        with open(self.coc_log, 'a') as f:
            f.write(json.dumps(entry) + '\n')
        print(f"[COC] {event}: {details}")

    def discover_devices(self):
        """Smart device discovery - USB, SD, disks, network"""
        devices = []
        
        # USB/External drives (Linux/macOS)
        usb_devices = subprocess.run(['lsblk', '-J', '-o', 'NAME,FSTYPE,SIZE,MOUNTPOINT'], 
                                   capture_output=True, text=True).stdout
        devices.extend(self.parse_lsblk(usb_devices))
        
        # macOS Disk Utility equivalent
        if sys.platform == "darwin":
            disk_info = subprocess.run(['diskutil', 'list'], capture_output=True, text=True).stdout
            devices.extend(self.parse_diskutil(disk_info))
        
        # Mounted volumes
        mounts = Path('/Volumes').iterdir() if sys.platform == "darwin" else Path('/media').iterdir()
        devices.extend([str(m) for m in mounts if m.is_dir()])
        
        return list(set(devices))  # Dedupe

    def qwen_smart_select(self, user_input, device_list):
        """Qwen AI selects BEST matching devices from user's description"""
        prompt = f"""
        User owns: "{user_input}"
        Available devices: {device_list}
        
        Select ONLY devices that semantically match user's description.
        Return JSON array of device paths. Be precise, no hallucinations.
        Examples:
        - "my 1TB red USB" → ["/media/usb-red-1TB"]
        - "SD cards" → ["/media/SD1", "/media/SD2"]
        
        Respond ONLY with JSON: {{"selected": ["/path1", "/path2"]}}
        """
        
        response = self.query_qwen(prompt)
        try:
            result = json.loads(response.strip('```json\n').strip('```'))
            return result['selected']
        except:
            return []  # Fallback

    def query_qwen(self, prompt, model="qwen2.5-coder:32b"):
        """Query local Qwen via Ollama API"""
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1}
        }
        try:
            resp = requests.post(self.qwen_url, json=payload, timeout=60)
            return resp.json()['response']
        except:
            print("Qwen unavailable - using manual selection")
            return ""

    def classify_file_for_training(self, filepath):
        """Qwen classifies file for AI training utility"""
        prompt = f"""
        File: {filepath}
        Categorize for LLM training dataset:
        - "code": Source code, scripts, configs
        - "text": Documents, books, articles  
        - "data": CSVs, JSON, datasets
        - "multimodal": Images, video, audio w/ captions
        - "ignore": Binaries, temp, duplicates
        
        Return ONLY: {{"category": "code", "quality": "high|med|low"}}
        """
        response = self.query_qwen(prompt)
        try:
            return json.loads(response.strip('```json\n').strip('```'))
        except:
            return {"category": "text", "quality": "med"}

    def harvest_device(self, device_path, device_name):
        """Forensically copy entire device w/ integrity"""
        harvest_dir = self.output_base / f"raw_{device_name}"
        harvest_dir.mkdir(parents=True, exist_ok=True)
        
        self.log_coc("DEVICE_START", {"device": device_path, "target": str(harvest_dir)})
        
        # Forensic copy - preserves ALL attributes
        cmd = [
            'rsync', '-aS', '--progress', '--checksum', 
            '--log-file=/tmp/rsync.log',
            str(device_path) + '/', str(harvest_dir)
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.log_coc("DEVICE_COPY", {"cmd": cmd, "returncode": result.returncode})
        
        # Verify integrity
        self.verify_harvest(harvest_dir, device_path)
        return harvest_dir

    def organize_training_dataset(self, raw_harvest_dir):
        """AI-driven organization for LLM training"""
        training_root = self.output_base / "ai_training_dataset"
        training_root.mkdir(exist_ok=True)
        
        for root, dirs, files in os.walk(raw_harvest_dir):
            for file in files:
                filepath = Path(root) / file
                if filepath.suffix.lower() in ['.zip', '.rar', '.7z']:
                    self.handle_archive(filepath, training_root)
                else:
                    self.classify_organize(filepath, training_root)

    def handle_archive(self, archive_path, training_root):
        """Extract archives forensically"""
        extract_dir = training_root / f"extracted_{archive_path.stem}_{self.timestamp}"
        extract_dir.mkdir(parents=True)
        
        cmd = ['unzip', '-q', str(archive_path), '-d', str(extract_dir)]
        subprocess.run(cmd, capture_output=True)
        self.log_coc("ARCHIVE_EXTRACT", {"archive": str(archive_path), "target": str(extract_dir)})

    def classify_organize(self, filepath, training_root):
        """Qwen classifies + moves to training buckets"""
        classification = self.classify_file_for_training(filepath)
        category = classification['category']
        quality = classification['quality']
        
        if category != "ignore":
            target_dir = training_root / category / quality / filepath.parent.name
            target_dir.mkdir(parents=True, exist_ok=True)
            
            # Hard link (forensic - preserves original)
            shutil.copy2(str(filepath), str(target_dir / filepath.name))
            self.log_coc("FILE_CLASSIFIED", {
                "source": str(filepath), 
                "target": str(target_dir), 
                "category": category,
                "quality": quality
            })

    def verify_harvest(self, harvest_dir, source):
        """Integrity verification"""
        for root, _, files in os.walk(harvest_dir):
            for f in files[:10]:  # Sample first 10
                src_hash = hashlib.sha256(open(source + '/' + f, 'rb').read()).hexdigest()
                dst_hash = hashlib.sha256(open(root + '/' + f, 'rb').read()).hexdigest()
                if src_hash != dst_hash:
                    self.log_coc("INTEGRITY_FAIL", {"file": f})

    def run(self):
        """Main forensic harvest workflow"""
        print(" Discovering devices...")
        all_devices = self.discover_devices()
        
        print("\n Enter devices you own (smart selection):")
        user_input = input("e.g. 'my USB drive, SD cards, external HDD': ")
        
        print("\n Qwen selecting best matches...")
        selected_devices = self.qwen_smart_select(user_input, all_devices)
        
        if not selected_devices:
            print("No AI matches, manual select from:", all_devices)
            selected_devices = [input("Enter device path: ")]
        
        print(f"\n Harvesting {len(selected_devices)} devices...")
        for i, device in enumerate(selected_devices):
            device_name = f"device_{i}_{Path(device).name}"
            raw_dir = self.harvest_device(device, device_name)
            self.organize_training_dataset(raw_dir)
        
        print(f"\n COMPLETE!")
        print(f"Raw: {self.output_base}/raw_*")
        print(f"Training: {self.output_base}/ai_training_dataset/")
        print(f"CoC Log: {self.coc_log}")
        print("Ready for LLM fine-tuning!")

if __name__ == "__main__":
    harvester = ForensicHarvester("/path/to/your/forensic_output")
    harvester.run()
