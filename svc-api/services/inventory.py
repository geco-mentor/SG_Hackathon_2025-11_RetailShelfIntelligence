"""
Inventory Management Service
Tracks store and warehouse inventory levels for restock feasibility analysis
"""
import sqlite3
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging
from timezone_utils import now_sgt, now_sgt_iso

logger = logging.getLogger(__name__)


@dataclass
class InventoryLevel:
    """Inventory level for a SKU at a store"""
    sku_id: str
    product_name: str
    store_id: str
    backroom_on_hand: int
    backroom_reserved: int
    backroom_available: int
    warehouse_available: int
    total_available: int
    can_restock: bool
    min_stock_level: int
    max_stock_level: int
    restock_needed: bool


@dataclass
class RestockAction:
    """Recommended restocking action"""
    sku_id: str
    product_name: str
    gap_id: str
    gap_capacity: int
    recommended_quantity: int
    source: str  # 'backroom', 'warehouse', 'supplier'
    feasibility: str  # 'immediate', 'request_transfer', 'order_required', 'out_of_stock'
    action_text: str
    priority: int  # 1-5, where 1 is highest
    estimated_time_hours: Optional[int]


class InventoryService:
    """Manages inventory levels and restocking recommendations"""

    def __init__(self, db_path: str = '/data/metadata.db'):
        """
        Initialize inventory service

        Args:
            db_path: Path to SQLite database
        """
        self.db_path = db_path
        logger.info("InventoryService initialized")

    def get_inventory_level(
        self,
        store_id: str,
        sku_id: str
    ) -> Optional[InventoryLevel]:
        """
        Get current inventory level for a SKU at a store

        Args:
            store_id: Store ID
            sku_id: Product SKU

        Returns:
            InventoryLevel object or None if not found
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            # Get store backroom inventory
            cursor.execute("""
                SELECT si.quantity_on_hand, si.quantity_reserved,
                       si.min_stock_level, si.max_stock_level,
                       p.name
                FROM store_inventory si
                JOIN products p ON si.sku_id = p.sku_id
                WHERE si.store_id = ? AND si.sku_id = ?
            """, (store_id, sku_id))

            store_row = cursor.fetchone()

            if not store_row:
                # No inventory record found
                logger.debug(f"No inventory record for {sku_id} at {store_id}")
                conn.close()
                return None

            on_hand, reserved, min_level, max_level, product_name = store_row
            backroom_available = max(0, on_hand - reserved)

            # Get warehouse inventory for this store
            cursor.execute("""
                SELECT SUM(wi.quantity_available)
                FROM warehouse_inventory wi
                JOIN store_warehouse_map swm
                    ON wi.warehouse_id = swm.warehouse_id
                WHERE swm.store_id = ?
                  AND wi.sku_id = ?
                  AND swm.is_active = 1
                ORDER BY swm.priority
            """, (store_id, sku_id))

            warehouse_row = cursor.fetchone()
            warehouse_available = warehouse_row[0] if warehouse_row and warehouse_row[0] else 0

            total_available = backroom_available + warehouse_available
            can_restock = total_available > 0
            restock_needed = on_hand < min_level

            return InventoryLevel(
                sku_id=sku_id,
                product_name=product_name,
                store_id=store_id,
                backroom_on_hand=on_hand,
                backroom_reserved=reserved,
                backroom_available=backroom_available,
                warehouse_available=warehouse_available,
                total_available=total_available,
                can_restock=can_restock,
                min_stock_level=min_level or 10,
                max_stock_level=max_level or 100,
                restock_needed=restock_needed
            )

        except Exception as e:
            logger.error(f"Error getting inventory level: {e}")
            return None
        finally:
            conn.close()

    def check_restock_feasibility(
        self,
        store_id: str,
        restock_recommendations: List[Dict]
    ) -> List[RestockAction]:
        """
        Check which restock recommendations are feasible based on inventory

        Args:
            store_id: Store ID
            restock_recommendations: List of recommendations from DimensionAnalyzer

        Returns:
            List of RestockAction objects with feasibility assessment
        """
        actions = []

        for rec in restock_recommendations:
            sku_id = rec.get('sku_id')
            gap_id = rec.get('gap_id')
            gap_capacity = rec.get('total_capacity', 0)
            product_name = rec.get('product_name', 'Unknown Product')

            # Get inventory level
            inventory = self.get_inventory_level(store_id, sku_id)

            if not inventory:
                # No inventory data - assume need to order
                action = RestockAction(
                    sku_id=sku_id,
                    product_name=product_name,
                    gap_id=gap_id,
                    gap_capacity=gap_capacity,
                    recommended_quantity=gap_capacity,
                    source='supplier',
                    feasibility='order_required',
                    action_text='Order from supplier - no inventory data',
                    priority=5,
                    estimated_time_hours=72  # 3 days
                )
                actions.append(action)
                continue

            # Determine optimal restock quantity and source
            action = self._determine_restock_action(
                inventory, gap_id, gap_capacity
            )
            actions.append(action)

        # Sort by priority (1 = highest)
        actions.sort(key=lambda a: a.priority)

        logger.info(f"Generated {len(actions)} restock actions for store {store_id}")

        return actions

    def _determine_restock_action(
        self,
        inventory: InventoryLevel,
        gap_id: str,
        gap_capacity: int
    ) -> RestockAction:
        """
        Determine best restock action based on inventory levels

        Args:
            inventory: Current inventory level
            gap_id: Gap identifier
            gap_capacity: How many units can fit

        Returns:
            RestockAction recommendation
        """
        sku_id = inventory.sku_id
        product_name = inventory.product_name

        # Scenario 1: Sufficient backroom inventory
        if inventory.backroom_available >= gap_capacity:
            return RestockAction(
                sku_id=sku_id,
                product_name=product_name,
                gap_id=gap_id,
                gap_capacity=gap_capacity,
                recommended_quantity=gap_capacity,
                source='backroom',
                feasibility='immediate',
                action_text=f'Restock {gap_capacity} units from backroom immediately',
                priority=1,
                estimated_time_hours=0  # Immediate
            )

        # Scenario 2: Partial backroom, need warehouse
        elif inventory.backroom_available > 0 and inventory.warehouse_available > 0:
            warehouse_needed = gap_capacity - inventory.backroom_available

            if inventory.warehouse_available >= warehouse_needed:
                return RestockAction(
                    sku_id=sku_id,
                    product_name=product_name,
                    gap_id=gap_id,
                    gap_capacity=gap_capacity,
                    recommended_quantity=gap_capacity,
                    source='backroom+warehouse',
                    feasibility='request_transfer',
                    action_text=f'Restock {inventory.backroom_available} from backroom, '
                               f'request {warehouse_needed} from warehouse',
                    priority=2,
                    estimated_time_hours=4  # 4 hours for warehouse transfer
                )
            else:
                # Partial fulfillment
                total_available = inventory.backroom_available + inventory.warehouse_available
                return RestockAction(
                    sku_id=sku_id,
                    product_name=product_name,
                    gap_id=gap_id,
                    gap_capacity=gap_capacity,
                    recommended_quantity=total_available,
                    source='backroom+warehouse',
                    feasibility='request_transfer',
                    action_text=f'Partial restock: {total_available} units available '
                               f'({gap_capacity - total_available} short)',
                    priority=3,
                    estimated_time_hours=4
                )

        # Scenario 3: Only warehouse inventory
        elif inventory.warehouse_available >= gap_capacity:
            return RestockAction(
                sku_id=sku_id,
                product_name=product_name,
                gap_id=gap_id,
                gap_capacity=gap_capacity,
                recommended_quantity=gap_capacity,
                source='warehouse',
                feasibility='request_transfer',
                action_text=f'Request {gap_capacity} units from warehouse',
                priority=2,
                estimated_time_hours=4
            )

        # Scenario 4: Partial warehouse only
        elif inventory.warehouse_available > 0:
            return RestockAction(
                sku_id=sku_id,
                product_name=product_name,
                gap_id=gap_id,
                gap_capacity=gap_capacity,
                recommended_quantity=inventory.warehouse_available,
                source='warehouse',
                feasibility='request_transfer',
                action_text=f'Partial restock from warehouse: {inventory.warehouse_available} units '
                           f'({gap_capacity - inventory.warehouse_available} short)',
                priority=3,
                estimated_time_hours=4
            )

        # Scenario 5: Out of stock - need to order
        else:
            return RestockAction(
                sku_id=sku_id,
                product_name=product_name,
                gap_id=gap_id,
                gap_capacity=gap_capacity,
                recommended_quantity=gap_capacity,
                source='supplier',
                feasibility='order_required',
                action_text=f'Out of stock - order {gap_capacity} units from supplier',
                priority=4,
                estimated_time_hours=72  # 3 days
            )

    def record_restock(
        self,
        store_id: str,
        sku_id: str,
        quantity: int,
        source: str = 'backroom',
        reference_id: str = None,
        notes: str = None
    ) -> bool:
        """
        Record a restock transaction

        Args:
            store_id: Store ID
            sku_id: Product SKU
            quantity: Quantity restocked (positive number)
            source: Source of stock ('backroom', 'warehouse', 'supplier')
            reference_id: Optional scan ID or order ID
            notes: Optional notes

        Returns:
            Success boolean
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            # Get current inventory
            cursor.execute("""
                SELECT quantity_on_hand
                FROM store_inventory
                WHERE store_id = ? AND sku_id = ?
            """, (store_id, sku_id))

            row = cursor.fetchone()
            if not row:
                logger.error(f"No inventory record for {sku_id} at {store_id}")
                return False

            quantity_before = row[0]
            quantity_after = quantity_before  # Will adjust based on source

            # Update inventory based on source
            if source == 'backroom':
                # Deduct from backroom (already counted in on_hand)
                # This is just moving from backroom to shelf
                # No change to on_hand, just a note
                pass

            elif source in ['warehouse', 'supplier']:
                # Add to on_hand
                quantity_after = quantity_before + quantity
                cursor.execute("""
                    UPDATE store_inventory
                    SET quantity_on_hand = ?,
                        last_updated = ?
                    WHERE store_id = ? AND sku_id = ?
                """, (quantity_after, now_sgt_iso(), store_id, sku_id))

            # Record transaction
            cursor.execute("""
                INSERT INTO inventory_transactions
                (transaction_type, store_id, sku_id, quantity_change,
                 quantity_before, quantity_after, reference_id, notes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                'restock',
                store_id,
                sku_id,
                quantity,
                quantity_before,
                quantity_after,
                reference_id,
                f"{source}: {notes}" if notes else source,
                now_sgt_iso()
            ))

            conn.commit()
            logger.info(f"Recorded restock: {quantity} units of {sku_id} at {store_id} from {source}")
            return True

        except Exception as e:
            logger.error(f"Error recording restock: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()

    def get_low_stock_items(
        self,
        store_id: str,
        threshold_pct: float = 0.5
    ) -> List[Dict]:
        """
        Get items that are running low in stock

        Args:
            store_id: Store ID
            threshold_pct: Alert when stock is below this % of max (default 50%)

        Returns:
            List of low stock items with details
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT si.sku_id, p.name, si.quantity_on_hand,
                       si.min_stock_level, si.max_stock_level
                FROM store_inventory si
                JOIN products p ON si.sku_id = p.sku_id
                WHERE si.store_id = ?
                  AND si.quantity_on_hand < (si.max_stock_level * ?)
                ORDER BY (si.quantity_on_hand / CAST(si.max_stock_level AS FLOAT)) ASC
            """, (store_id, threshold_pct))

            low_stock_items = []
            for row in cursor.fetchall():
                sku_id, name, on_hand, min_level, max_level = row
                stock_pct = (on_hand / max_level) * 100 if max_level > 0 else 0

                low_stock_items.append({
                    'sku_id': sku_id,
                    'product_name': name,
                    'quantity_on_hand': on_hand,
                    'min_stock_level': min_level,
                    'max_stock_level': max_level,
                    'stock_percentage': stock_pct,
                    'urgency': 'critical' if on_hand < min_level else 'low'
                })

            return low_stock_items

        finally:
            conn.close()
