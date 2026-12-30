"""
Culture Facility Importer
문화시설(영화관, 미술관, 도서관 등) + 공원 데이터를 Neo4j에 임포트하고 Property와 연결합니다.
"""
import sys
from pathlib import Path
import os
import glob
from collections import Counter
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from config import Config
from database import Database


class CultureImporter:
    def __init__(self):
        self.driver = Database.get_driver()
        self.data_dir = os.path.join(Config.BASE_DIR, "data", "GraphDB_data")
    
    def _get_existing_count(self, session, label):
        result = session.run(f"MATCH (n:{label}) RETURN count(n) as cnt")
        return result.single()["cnt"]
    
    def _get_property_count(self, session):
        result = session.run("MATCH (p:Property) RETURN count(p) as cnt")
        return result.single()["cnt"]
    
    def _get_link_count(self, session, rel_type):
        result = session.run(f"MATCH ()-[r:{rel_type}]->() RETURN count(r) as cnt")
        return result.single()["cnt"]
    
    # ==================== 문화시설 ====================
    def import_culture_nodes(self):
        """문화시설 노드 임포트"""
        print("Importing Culture nodes...")
        
        with self.driver.session() as session:
            existing = self._get_existing_count(session, "Culture")
            if existing > 0:
                print(f"  ⏭ Culture nodes already exist ({existing}). Skipping.")
                return
            
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (c:Culture) REQUIRE c.id IS UNIQUE")
            session.run("CREATE POINT INDEX culture_location_index IF NOT EXISTS FOR (c:Culture) ON (c.location)")
            
            # 1. 문화공간 데이터
            culture_file = os.path.join(self.data_dir, "culture", "서울시 문화공간 정보.csv")
            if os.path.exists(culture_file):
                df = pd.read_csv(culture_file, encoding='utf-8')
                print(f"  Found {len(df)} culture spaces")
                
                batch = []
                for idx, row in df.iterrows():
                    lat = row.get('위도') or row.get('WGS84위도')
                    lon = row.get('경도') or row.get('WGS84경도')
                    name = row.get('시설명') or row.get('문화공간명') or f"Culture_{idx}"
                    category = row.get('분류') or row.get('카테고리') or 'culture'
                    
                    if pd.notna(lat) and pd.notna(lon):
                        batch.append({
                            "id": f"CULTURE_{idx}",
                            "name": str(name),
                            "category": str(category),
                            "lat": float(lat),
                            "lon": float(lon)
                        })
                    
                    if len(batch) >= 100:
                        self._insert_culture_batch(session, batch)
                        batch = []
                
                if batch:
                    self._insert_culture_batch(session, batch)
                print(f"  Imported {len(df)} culture spaces")
            
            # 2. 영화관 데이터
            cinema_file = os.path.join(self.data_dir, "culture", "서울시 영화상영관 인허가 정보.csv")
            if os.path.exists(cinema_file):
                df = pd.read_csv(cinema_file, encoding='utf-8')
                print(f"  Found {len(df)} cinemas")
                
                batch = []
                for idx, row in df.iterrows():
                    lat = row.get('위도') or row.get('WGS84위도')
                    lon = row.get('경도') or row.get('WGS84경도')
                    name = row.get('사업장명') or row.get('상호명') or f"Cinema_{idx}"
                    
                    if pd.notna(lat) and pd.notna(lon):
                        batch.append({
                            "id": f"CINEMA_{idx}",
                            "name": str(name),
                            "category": "영화관",
                            "lat": float(lat),
                            "lon": float(lon)
                        })
                    
                    if len(batch) >= 100:
                        self._insert_culture_batch(session, batch)
                        batch = []
                
                if batch:
                    self._insert_culture_batch(session, batch)
                print(f"  Imported {len(df)} cinemas")
        
        print("Finished importing Culture nodes.")
    
    def _insert_culture_batch(self, session, batch):
        session.run("""
        UNWIND $batch as row
        MERGE (c:Culture {id: row.id})
        SET c.name = row.name,
            c.category = row.category,
            c.latitude = row.lat,
            c.longitude = row.lon,
            c.location = point({latitude: row.lat, longitude: row.lon})
        WITH c, row
        
        // 카테고리별 라벨 추가
        CALL {
            WITH c, row
            WITH c, row WHERE row.category = '영화관'
            SET c:Cinema
        }
        CALL {
            WITH c, row
            WITH c, row WHERE row.category = '미술관'
            SET c:ArtGallery
        }
        CALL {
            WITH c, row
            WITH c, row WHERE row.category = '공연장'
            SET c:PerformanceHall
        }
        CALL {
            WITH c, row
            WITH c, row WHERE row.category = '박물관/기념관'
            SET c:Museum
        }
        CALL {
            WITH c, row
            WITH c, row WHERE row.category = '도서관'
            SET c:Library
        }
        CALL {
            WITH c, row
            WITH c, row WHERE row.category = '문화원'
            SET c:CultureCenter
        }
        """, batch=batch)
    
    def link_culture(self):
        """Property와 Culture 간 NEAR_CULTURE 관계 생성 (500m 이내)"""
        print("Linking Culture facilities (500m)...")
        
        with self.driver.session() as session:
            total = self._get_property_count(session)
            if total == 0:
                print("  ⚠ No properties found. Skipping.")
                return
            
            print(f"  Total properties: {total}")
            
            batch_size = 500
            offset = 0
            linked_count = 0
            
            while offset < total:
                result = session.run("""
                    MATCH (p:Property)
                    WITH p SKIP $offset LIMIT $limit
                    MATCH (c:Culture)
                    WHERE point.distance(c.location, p.location) < 500
                    MERGE (p)-[r:NEAR_CULTURE]->(c)
                    SET r.distance = toInteger(round(point.distance(p.location, c.location))),
                        r.walking_time = toInteger(round((point.distance(p.location, c.location) * 1.3) / 80))
                    RETURN count(r) as cnt
                """, offset=offset, limit=batch_size)
                linked_count += result.single()["cnt"]
                offset += batch_size
                progress = min(offset, total)
                print(f"  Culture linking: {progress}/{total} ({progress*100//total}%) - {linked_count} links")
        
        print(f"Finished linking Culture facilities. Total links: {linked_count}")
    
    # ==================== 공원 ====================
    def park_rows(self):
        """관리번호가 충돌한 공원만 이름과 좌표로 구분한다."""
        parks = {}
        paths = sorted(glob.glob(os.path.join(self.data_dir, "park", "*.csv")))
        if not paths:
            raise FileNotFoundError("공원 CSV 파일이 없습니다.")
        for path in paths:
            try:
                frame = pd.read_csv(path, encoding="cp949", dtype={"관리번호": str})
            except UnicodeDecodeError:
                frame = pd.read_csv(path, encoding="utf-8-sig", dtype={"관리번호": str})
            for _, row in frame.dropna(subset=["위도", "경도"]).iterrows():
                if pd.isna(row["관리번호"]) or pd.isna(row["공원명"]):
                    raise ValueError(f"공원 관리번호 또는 공원명 누락: {path}")
                number = row["관리번호"].strip()
                name = str(row["공원명"]).strip()
                lat, lon = float(row["위도"]), float(row["경도"])
                area = row.get("공원면적", 0)
                parks[number, name, lat, lon] = {
                    "management_id": number, "name": name, "lat": lat, "lon": lon,
                    "area": 0.0 if pd.isna(area) else float(area),
                    "type": str(row["공원구분"]),
                }
        counts = Counter(key[0] for key in parks)
        for (number, name, lat, lon), row in parks.items():
            row["id"] = number if counts[number] == 1 else f"{number}:{name}:{lat}:{lon}"
        return list(parks.values())

    @staticmethod
    def _merge_parks(tx, rows):
        # 기존 노드의 ID만 바꾸면 연결된 매물과의 거리 관계가 보존된다.
        collisions = [row for row in rows if row["id"] != row["management_id"]]
        tx.run("""
            UNWIND $rows AS row
            MATCH (pk:Park {id: row.management_id})
            WHERE trim(pk.name) = row.name
              AND abs(pk.latitude - row.lat) < 0.0000001
              AND abs(pk.longitude - row.lon) < 0.0000001
            SET pk.id = row.id
        """, rows=collisions).consume()
        unresolved = tx.run("""
            MATCH (pk:Park) WHERE pk.id IN $numbers RETURN collect(pk.id) AS ids
        """, numbers=list({row["management_id"] for row in collisions})).single()["ids"]
        if unresolved:
            raise ValueError(f"기존 공원과 원본 좌표 불일치: {unresolved}")
        tx.run("""
            UNWIND $rows AS row
            MERGE (pk:Park {id: row.id})
            SET pk.management_id = row.management_id, pk.name = row.name,
                pk.type = row.type, pk.area = row.area,
                pk.latitude = row.lat, pk.longitude = row.lon,
                pk.location = point({latitude: row.lat, longitude: row.lon})
        """, rows=rows).consume()

    def import_park(self):
        rows = self.park_rows()
        with self.driver.session() as session:
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (p:Park) REQUIRE p.id IS UNIQUE").consume()
            session.run("CREATE POINT INDEX park_location_index IF NOT EXISTS FOR (p:Park) ON (p.location)").consume()
            session.execute_write(self._merge_parks, rows)
        print(f"Imported {len(rows)} parks.")

    def link_park(self):
        """Property와 Park 간 NEAR_PARK 관계 생성 (500m 이내)"""
        print("Linking Parks (500m)...")
        
        with self.driver.session() as session:
            total = self._get_property_count(session)
            if total == 0:
                print("  ⚠ No properties found. Skipping.")
                return
            print(f"  Total properties: process: {total}")
            
            batch_size = 500
            offset = 0
            linked_count = 0
            
            while offset < total:
                result = session.run("""
                    MATCH (p:Property)
                    WITH p ORDER BY p.id SKIP $offset LIMIT $limit
                    MATCH (pk:Park)
                    WHERE point.distance(pk.location, p.location) < 500
                    MERGE (p)-[r:NEAR_PARK]->(pk)
                    SET r.distance = toInteger(round(point.distance(p.location, pk.location))),
                        r.walking_time = toInteger(round((point.distance(p.location, pk.location) * 1.3) / 80))
                    RETURN count(r) as cnt
                """, offset=offset, limit=batch_size)
                linked_count += result.single()["cnt"]
                offset += batch_size
                progress = min(offset, total)
                print(f"  Park linking: {progress}/{total} ({progress*100//total}%) - {linked_count} links")
        
        print(f"Finished linking Parks. Total links: {linked_count}")


if __name__ == "__main__":
    importer = CultureImporter()
    importer.import_culture_nodes()
    importer.link_culture()
    importer.import_park()
    importer.link_park()
    Database.close()

