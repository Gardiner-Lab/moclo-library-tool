"""
Final Plasmid model for assembled MoClo plasmids.

This module provides the FinalPlasmid class for managing complete
plasmids assembled from backbones and cassettes.
"""

import uuid
import json
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from app.models.database import get_connection


class FinalPlasmid:
    """
    Represents a final assembled MoClo plasmid.
    
    A final plasmid is created by inserting one or more cassettes
    into a backbone vector.
    """
    
    def __init__(
        self,
        id: str,
        name: str,
        owner_id: str,
        backbone_id: str,
        cassette_ids: List[str],
        assembled_sequence: str,
        features: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        created_at: Optional[datetime] = None
    ):
        """
        Initialize a FinalPlasmid instance.
        
        Args:
            id: Unique identifier
            name: Plasmid name
            owner_id: ID of user who created this plasmid
            backbone_id: ID of the backbone used
            cassette_ids: List of cassette IDs inserted
            assembled_sequence: Final assembled DNA sequence
            features: List of all features (from backbone + cassettes)
            metadata: Additional metadata
            created_at: Creation timestamp
        """
        self.id = id
        self.name = name
        self.owner_id = owner_id
        self.backbone_id = backbone_id
        self.cassette_ids = cassette_ids
        self.assembled_sequence = assembled_sequence.upper()
        self.features = features or []
        self.metadata = metadata or {}
        self.created_at = created_at or datetime.now(timezone.utc)
    
    @property
    def size(self) -> int:
        """Get the size of the plasmid in base pairs."""
        return len(self.assembled_sequence)
    
    @property
    def cassette_count(self) -> int:
        """Get the number of cassettes in this plasmid."""
        return len(self.cassette_ids)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert plasmid to dictionary representation.
        
        Returns:
            Dictionary with plasmid data
        """
        return {
            'id': self.id,
            'name': self.name,
            'owner_id': self.owner_id,
            'backbone_id': self.backbone_id,
            'cassette_ids': self.cassette_ids,
            'cassette_count': self.cassette_count,
            'assembled_sequence': self.assembled_sequence,
            'size': self.size,
            'features': self.features,
            'metadata': self._metadata_with_plasmid_sizes(),
            'created_at': self.created_at.isoformat()
        }

    def _metadata_with_plasmid_sizes(self) -> Optional[Dict[str, Any]]:
        """
        The stored metadata, with every reaction fragment's size re-resolved.

        The assembly strategy is frozen into the record at assembly time, so
        plasmids built before this was fixed carry a dummy's 23 bp insert
        length where the calculator expects its whole plasmid — and they would
        carry it for ever, because nothing rewrites a stored strategy. The
        number is worked out again on the way out, from the part if it is still
        in the library. The record itself is left alone: this is a read.
        """
        metadata = self.metadata
        if not isinstance(metadata, dict):
            return metadata

        strategy = metadata.get('moclo_strategy')
        if not isinstance(strategy, dict) or not strategy.get('fragments'):
            return metadata

        from app.services.plasmid_size import looks_plasmid_sized

        # The common case, and the one the plasmid list asks for over and over:
        # every fragment is already sized as a plasmid, so there is nothing to
        # work out and nothing to look up.
        def _settled(fragment):
            if not isinstance(fragment, dict):
                return True
            size = fragment.get('size')
            return isinstance(size, int) and looks_plasmid_sized(size)

        if all(_settled(f) for f in strategy['fragments']):
            return metadata

        from app.services.plasmid_assembly import _fragment_plasmid_size

        repaired = []
        changed = False
        for fragment in strategy['fragments']:
            if not isinstance(fragment, dict) or fragment.get('role') == 'vector':
                repaired.append(fragment)
                continue
            size, recorded = _fragment_plasmid_size(fragment)
            if size != fragment.get('size') or 'size_recorded' not in fragment:
                changed = True
                fragment = {**fragment, 'size': size, 'size_recorded': recorded}
            repaired.append(fragment)

        if not changed:
            return metadata
        return {**metadata,
                'moclo_strategy': {**strategy, 'fragments': repaired}}
    
    @staticmethod
    def create(
        name: str,
        owner_id: str,
        backbone_id: str,
        cassette_ids: List[str],
        assembled_sequence: str,
        features: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> 'FinalPlasmid':
        """
        Create a new final plasmid and store it in the database.
        
        Args:
            name: Plasmid name
            owner_id: ID of user creating the plasmid
            backbone_id: ID of backbone used
            cassette_ids: List of cassette IDs
            assembled_sequence: Final assembled sequence
            features: List of features
            metadata: Additional metadata
            
        Returns:
            Created FinalPlasmid instance
            
        Raises:
            ValueError: If required fields are invalid
        """
        # Validate inputs
        if not name or not name.strip():
            raise ValueError("Plasmid name cannot be empty")
        
        if not assembled_sequence or not assembled_sequence.strip():
            raise ValueError("Assembled sequence cannot be empty")
        
        if not cassette_ids:
            raise ValueError("At least one cassette is required")
        
        # Generate unique ID
        plasmid_id = str(uuid.uuid4())
        
        # Create plasmid instance
        plasmid = FinalPlasmid(
            id=plasmid_id,
            name=name.strip(),
            owner_id=owner_id,
            backbone_id=backbone_id,
            cassette_ids=cassette_ids,
            assembled_sequence=assembled_sequence.strip(),
            features=features,
            metadata=metadata
        )
        
        # Store in database
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO final_plasmids (
                id, name, owner_id, backbone_id, cassette_ids,
                assembled_sequence, features, metadata, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            plasmid.id,
            plasmid.name,
            plasmid.owner_id,
            plasmid.backbone_id,
            json.dumps(plasmid.cassette_ids),
            plasmid.assembled_sequence,
            json.dumps(plasmid.features),
            json.dumps(plasmid.metadata),
            plasmid.created_at.isoformat()
        ))
        
        conn.commit()
        conn.close()
        
        return plasmid
    
    @staticmethod
    def get_by_id(plasmid_id: str) -> Optional['FinalPlasmid']:
        """
        Retrieve a plasmid by its ID.
        
        Args:
            plasmid_id: Plasmid ID to look up
            
        Returns:
            FinalPlasmid instance if found, None otherwise
        """
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, name, owner_id, backbone_id, cassette_ids,
                   assembled_sequence, features, metadata, created_at
            FROM final_plasmids
            WHERE id = ?
        ''', (plasmid_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row is None:
            return None
        
        return FinalPlasmid(
            id=row[0],
            name=row[1],
            owner_id=row[2],
            backbone_id=row[3],
            cassette_ids=json.loads(row[4]),
            assembled_sequence=row[5],
            features=json.loads(row[6]) if row[6] else [],
            metadata=json.loads(row[7]) if row[7] else {},
            created_at=datetime.fromisoformat(row[8])
        )
    
    @staticmethod
    def get_by_owner(owner_id: str) -> List['FinalPlasmid']:
        """
        Get all plasmids owned by a specific user.
        
        Args:
            owner_id: User ID
            
        Returns:
            List of FinalPlasmid instances
        """
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, name, owner_id, backbone_id, cassette_ids,
                   assembled_sequence, features, metadata, created_at
            FROM final_plasmids
            WHERE owner_id = ?
            ORDER BY created_at DESC
        ''', (owner_id,))
        
        rows = cursor.fetchall()
        conn.close()
        
        plasmids = []
        for row in rows:
            plasmid = FinalPlasmid(
                id=row[0],
                name=row[1],
                owner_id=row[2],
                backbone_id=row[3],
                cassette_ids=json.loads(row[4]),
                assembled_sequence=row[5],
                features=json.loads(row[6]) if row[6] else [],
                metadata=json.loads(row[7]) if row[7] else {},
                created_at=datetime.fromisoformat(row[8])
            )
            plasmids.append(plasmid)
        
        return plasmids
    
    @staticmethod
    def get_all() -> List['FinalPlasmid']:
        """
        Get all plasmids in the database.
        
        Returns:
            List of all FinalPlasmid instances
        """
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, name, owner_id, backbone_id, cassette_ids,
                   assembled_sequence, features, metadata, created_at
            FROM final_plasmids
            ORDER BY created_at DESC
        ''')
        
        rows = cursor.fetchall()
        conn.close()
        
        plasmids = []
        for row in rows:
            plasmid = FinalPlasmid(
                id=row[0],
                name=row[1],
                owner_id=row[2],
                backbone_id=row[3],
                cassette_ids=json.loads(row[4]),
                assembled_sequence=row[5],
                features=json.loads(row[6]) if row[6] else [],
                metadata=json.loads(row[7]) if row[7] else {},
                created_at=datetime.fromisoformat(row[8])
            )
            plasmids.append(plasmid)
        
        return plasmids
    
    def delete(self) -> None:
        """
        Delete this plasmid from the database.

        Parts live in their own database and keep the id of the plasmid they
        were cut from, so deleting a plasmid leaves them pointing at nothing.
        Any such part is given this plasmid's size first; without it the
        reaction calculator falls back to a guess, and the part's size would be
        lost for good when the plasmid goes.
        """
        self._keep_size_on_dependent_parts()
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute('DELETE FROM final_plasmids WHERE id = ?', (self.id,))

        conn.commit()
        conn.close()

    def dependent_parts(self) -> List[Dict[str, Any]]:
        """
        The parts that were cut from this plasmid, as {'id', 'name'}.

        They are in their own database and only name this plasmid by id, so
        deleting it leaves them pointing at nothing. Whoever is deleting should
        be told which parts those are first.
        """
        try:
            from app.models.parts_database import get_parts_database
            with get_parts_database().get_connection() as conn:
                rows = conn.execute(
                    'SELECT id, name FROM parts WHERE plasmid_id = ? ORDER BY name', (self.id,)
                ).fetchall()
            return [{'id': r['id'], 'name': r['name']} for r in rows]
        except Exception:  # noqa: BLE001
            return []

    def _keep_size_on_dependent_parts(self) -> None:
        """Record this plasmid's size on the parts that were cut from it."""
        try:
            size = self.size
            if not size:
                return
            from app.models.parts_database import get_parts_database
            with get_parts_database().get_connection() as conn:
                conn.execute(
                    'UPDATE parts SET size = ? WHERE plasmid_id = ? AND (size IS NULL OR size = 0)',
                    (int(size), self.id),
                )
        except Exception:  # noqa: BLE001  — never block the delete over this
            pass
    
    def update(self) -> None:
        """Update this plasmid in the database."""
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE final_plasmids
            SET name = ?, assembled_sequence = ?,
                features = ?, metadata = ?
            WHERE id = ?
        ''', (
            self.name,
            self.assembled_sequence,
            json.dumps(self.features),
            json.dumps(self.metadata),
            self.id
        ))
        
        conn.commit()
        conn.close()
