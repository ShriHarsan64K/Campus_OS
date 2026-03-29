import json
import time
from pathlib import Path
from typing import List, Dict

class SRMISTScraper:
    """Scraper for SRMIST public website data"""
    
    def __init__(self, output_dir: str = "data/scraped"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def scrape_all(self) -> Dict[str, List]:
        """Scrape all data types (Phase 1: Mock data)"""
        print("🕷️ Starting SRMIST data collection...")
        
        data = {
            "academic_calendar": self._get_academic_calendar(),
            "departments": self._get_departments(),
            "events": self._get_events(),
            "metadata": {
                "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                "source": "Mock Data (Phase 1)"
            }
        }
        
        print(f"✅ Collected {len(data['academic_calendar'])} calendar events")
        print(f"✅ Collected {len(data['departments'])} departments")
        print(f"✅ Collected {len(data['events'])} events")
        
        return data
    
    def _get_academic_calendar(self) -> List[Dict]:
        return [
            {
                "event_name": "Mid-Term Examination",
                "date_start": "2026-09-15",
                "date_end": "2026-09-20",
                "category": "exam",
                "description": "Mid-term exams for all UG/PG programs",
                "source": "mock"
            },
            {
                "event_name": "End Semester Examination",
                "date_start": "2026-11-20",
                "date_end": "2026-11-30",
                "category": "exam",
                "description": "End semester exams",
                "source": "mock"
            }
        ]
    
    def _get_departments(self) -> List[Dict]:
        return [
            {
                "name": "Department of Computing Technologies",
                "code": "DCT",
                "location": "Tech Park, SRM University",
                "contact_email": "dct@srmist.edu.in",
                "programs": ["B.Tech CSE", "M.Tech AI/ML"],
                "source": "mock"
            }
        ]
    
    def _get_events(self) -> List[Dict]:
        return [
            {
                "title": "AI Workshop - LangChain Basics",
                "date": "2026-03-20",
                "time": "2:00 PM",
                "venue": "Tech Park Seminar Hall",
                "category": "technical",
                "description": "Learn to build autonomous agents",
                "source": "mock"
            }
        ]
    
    def save_to_file(self, data: Dict, filename: str):
        filepath = self.output_dir / filename
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"💾 Saved to {filepath}")

if __name__ == "__main__":
    scraper = SRMISTScraper()
    all_data = scraper.scrape_all()
    scraper.save_to_file(all_data, "srmist_data.json")
    print("\n✅ Data collection complete!")