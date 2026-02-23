"""
app/services/purchase_order_service.py
Purchase Order Service.
Handles PO operations: list, detail, share, PDF generation.
"""

from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import and_
from app.db.models.purchase_orders import PurchaseOrder
from app.db.models.purchase_order_items import PurchaseOrderItem
from app.db.models.vendor import Vendor
from app.db.models.product import Product
from app.db.models.store import Store
from datetime import datetime, timedelta
import secrets


class PurchaseOrderService:
    """Service for managing purchase orders."""
    
    def __init__(self, db: Session):
        self.db = db
    
    # ============================================================
    # LIST & DETAIL
    # ============================================================
    
    def get_purchase_orders(
        self, 
        store_id: str, 
        status: Optional[str] = None
    ) -> List[Dict]:
        """
        Get all purchase orders for a store.
        """
        query = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.store_id == store_id
        )
        
        if status:
            query = query.filter(PurchaseOrder.status == status)
        
        pos = query.order_by(PurchaseOrder.created_at.desc()).all()
        
        result = []
        for po in pos:
            result.append({
                "id": str(po.id),
                "po_number": po.po_number,
                "vendor_id": str(po.vendor_id) if po.vendor_id else None,
                "vendor_name": po.vendor_name,
                "status": po.status,
                "total_items": po.total_items,
                "total_quantity": po.total_quantity,
                "total_cost": float(po.total_cost or 0),
                "created_at": po.created_at.isoformat(),
                "shared_at": po.shared_at.isoformat() if po.shared_at else None,
                "share_token": po.share_token,
                "expected_delivery_date": po.expected_delivery_date.isoformat() if po.expected_delivery_date else None
            })
        
        return result
    
    def get_po_detail(self, po_id: str) -> Optional[Dict]:
        """
        Get detailed view of a purchase order.
        """
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            return None
        
        items = self.db.query(PurchaseOrderItem).filter(
            PurchaseOrderItem.purchase_order_id == po_id
        ).all()
        
        item_details = []
        for item in items:
            item_details.append({
                "product_id": str(item.product_id) if item.product_id else None,
                "sku": item.product_sku,
                "product_name": item.product_title,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price or 0),
                "total_price": float(item.total_price or 0)
            })
        
        vendor_email = None
        vendor_address = None
        
        if po.vendor:
            vendor_email = po.vendor.email
            vendor_address = getattr(po.vendor, 'full_address', None)
        
        # Get store name
        store = self.db.query(Store).filter(Store.id == po.store_id).first()
        store_name = store.shopify_store_url.replace('.myshopify.com', '') if store else "Unknown"
        
        return {
            "id": str(po.id),
            "po_number": po.po_number,
            "vendor_id": str(po.vendor_id) if po.vendor_id else None,
            "vendor_name": po.vendor_name,
            "vendor_email": vendor_email,
            "vendor_address": vendor_address,
            "store_name": store_name,
            "status": po.status,
            "total_items": po.total_items,
            "total_quantity": po.total_quantity,
            "total_cost": float(po.total_cost or 0),
            "notes": po.notes,
            "items": item_details,
            "created_at": po.created_at.isoformat(),
            "expected_delivery_date": po.expected_delivery_date.isoformat() if po.expected_delivery_date else None,
            "shared_at": po.shared_at.isoformat() if po.shared_at else None,
            "share_token": po.share_token,
            "share_expires_at": po.share_expires_at.isoformat() if po.share_expires_at else None
        }
    
    # ============================================================
    # SHAREABLE LINK
    # ============================================================
    
    def generate_share_link(self, po_id: str) -> Dict:
        """
        Generate a shareable link for a purchase order.
        
        If link already exists and hasn't expired, return existing.
        If expired, generate a new one.
        
        Args:
            po_id: PO UUID
            
        Returns:
            Dict with share_token, share_url, expires_at
        """
        from app.config import settings
        
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            raise ValueError(f"Purchase order {po_id} not found")
        
        now = datetime.utcnow()
        
        # If link exists and hasn't expired, return existing
        if po.share_token and po.share_expires_at and po.share_expires_at > now:
            print(f"📎 Returning existing share link for {po.po_number}")
            base_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
            return {
                "share_token": po.share_token,
                "share_url": f"{base_url}/po/{po.share_token}",
                "shared_at": po.shared_at.isoformat(),
                "expires_at": po.share_expires_at.isoformat(),
                "is_new": False
            }
        
        # Generate new token
        share_token = secrets.token_urlsafe(32)  # 43 chars, URL-safe
        shared_at = now
        expires_at = now + timedelta(days=30)
        
        po.share_token = share_token
        po.shared_at = shared_at
        po.share_expires_at = expires_at
        po.status = "shared"
        
        self.db.commit()
        
        base_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
        
        print(f"🔗 Share link generated for {po.po_number}")
        print(f"   Token: {share_token[:10]}...")
        print(f"   Expires: {expires_at.isoformat()}")
        
        return {
            "share_token": share_token,
            "share_url": f"{base_url}/po/{share_token}",
            "shared_at": shared_at.isoformat(),
            "expires_at": expires_at.isoformat(),
            "is_new": True
        }
    
    def get_public_po(self, share_token: str) -> Optional[Dict]:
        """
        Get PO data for public share page (no auth required).
        
        Returns None if token invalid or expired.
        
        Args:
            share_token: The share token from the URL
            
        Returns:
            PO data for vendor view, or None
        """
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.share_token == share_token
        ).first()
        
        if not po:
            return None
        
        # Check expiry
        if po.share_expires_at and po.share_expires_at < datetime.utcnow():
            return {"expired": True, "po_number": po.po_number}
        
        # Get items
        items = self.db.query(PurchaseOrderItem).filter(
            PurchaseOrderItem.purchase_order_id == po.id
        ).all()
        
        item_details = []
        for item in items:
            item_details.append({
                "sku": item.product_sku,
                "product_name": item.product_title,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price or 0),
                "total_price": float(item.total_price or 0)
            })
        
        # Get store name for "from" field
        store = self.db.query(Store).filter(Store.id == po.store_id).first()
        store_name = store.shopify_store_url.replace('.myshopify.com', '') if store else "Unknown Store"
        
        return {
            "po_number": po.po_number,
            "store_name": store_name,
            "vendor_name": po.vendor_name,
            "status": po.status,
            "total_items": po.total_items,
            "total_quantity": po.total_quantity,
            "total_cost": float(po.total_cost or 0),
            "notes": po.notes,
            "items": item_details,
            "created_at": po.created_at.isoformat(),
            "expected_delivery_date": po.expected_delivery_date.isoformat() if po.expected_delivery_date else None,
            "expired": False
        }
    
    # ============================================================
    # PDF GENERATION (Branded)
    # ============================================================
    
    def generate_po_pdf(self, po_id: str) -> str:
        """
        Generate a branded PDF for a purchase order.
        Used for both authenticated download and public share page.
        
        Args:
            po_id: PO UUID
            
        Returns:
            Path to generated PDF file
        """
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.units import inch
        from reportlab.lib.colors import HexColor
        from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
            HRFlowable
        )
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        import os
        import tempfile
        
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.id == po_id
        ).first()
        
        if not po:
            raise ValueError(f"Purchase order {po_id} not found")
        
        # Get items
        items = self.db.query(PurchaseOrderItem).filter(
            PurchaseOrderItem.purchase_order_id == po_id
        ).all()
        
        # Get store name
        store = self.db.query(Store).filter(Store.id == po.store_id).first()
        store_name = store.shopify_store_url.replace('.myshopify.com', '').title() if store else "Unknown"
        
        # ---- Colors ----
        INDIGO = HexColor("#6366F1")
        DARK = HexColor("#111827")
        GRAY = HexColor("#6B7280")
        LIGHT_BG = HexColor("#F3F4F6")
        WHITE = HexColor("#FFFFFF")
        BORDER_COLOR = HexColor("#E5E7EB")
        
        # ---- File setup ----
        temp_dir = tempfile.gettempdir()
        pdf_filename = f"PO-{po.po_number}.pdf"
        pdf_path = os.path.join(temp_dir, pdf_filename)
        
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=letter,
            topMargin=0.75 * inch,
            bottomMargin=0.75 * inch,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch
        )
        
        # ---- Styles ----
        styles = getSampleStyleSheet()
        
        style_brand = ParagraphStyle(
            'Brand',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=22,
            textColor=INDIGO,
            spaceAfter=2
        )
        
        style_tagline = ParagraphStyle(
            'Tagline',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=8,
            textColor=GRAY,
            spaceAfter=16
        )
        
        style_title = ParagraphStyle(
            'POTitle',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=18,
            textColor=DARK,
            spaceAfter=4
        )
        
        style_subtitle = ParagraphStyle(
            'POSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=10,
            textColor=GRAY,
            spaceAfter=2
        )
        
        style_label = ParagraphStyle(
            'Label',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=9,
            textColor=GRAY,
            spaceAfter=1
        )
        
        style_value = ParagraphStyle(
            'Value',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=11,
            textColor=DARK,
            spaceAfter=8
        )
        
        style_section = ParagraphStyle(
            'SectionHeader',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=12,
            textColor=DARK,
            spaceBefore=16,
            spaceAfter=8
        )
        
        style_footer = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=8,
            textColor=GRAY,
            alignment=TA_CENTER
        )
        
        style_total_label = ParagraphStyle(
            'TotalLabel',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=11,
            textColor=DARK,
            alignment=TA_RIGHT
        )
        
        style_total_value = ParagraphStyle(
            'TotalValue',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=13,
            textColor=INDIGO,
            alignment=TA_RIGHT
        )
        
        # ---- Build content ----
        story = []
        
        # -- Header: Brand --
        story.append(Paragraph("Predix", style_brand))
        story.append(Paragraph("AI-Powered Inventory Intelligence", style_tagline))
        
        # -- Divider --
        story.append(HRFlowable(
            width="100%", thickness=1, color=BORDER_COLOR,
            spaceBefore=4, spaceAfter=16
        ))
        
        # -- PO Title --
        story.append(Paragraph("PURCHASE ORDER", style_title))
        story.append(Paragraph(po.po_number, style_subtitle))
        story.append(Spacer(1, 16))
        
        # -- Info Grid (From / To / Dates) --
        # Build as a 2-column table for clean layout
        
        # Format dates
        created_str = po.created_at.strftime("%B %d, %Y") if po.created_at else "N/A"
        delivery_str = po.expected_delivery_date.strftime("%B %d, %Y") if po.expected_delivery_date else "N/A"
        
        left_col = []
        left_col.append(Paragraph("FROM", style_label))
        left_col.append(Paragraph(store_name, style_value))
        left_col.append(Paragraph("DATE", style_label))
        left_col.append(Paragraph(created_str, style_value))
        
        right_col = []
        right_col.append(Paragraph("TO (VENDOR)", style_label))
        right_col.append(Paragraph(po.vendor_name, style_value))
        right_col.append(Paragraph("EXPECTED DELIVERY", style_label))
        right_col.append(Paragraph(delivery_str, style_value))
        
        # Combine into paragraphs for each cell
        left_content = "<br/>".join([
            f"<b><font size='9' color='#6B7280'>FROM</font></b>",
            f"<font size='11' color='#111827'>{store_name}</font>",
            f"<br/><b><font size='9' color='#6B7280'>DATE</font></b>",
            f"<font size='11' color='#111827'>{created_str}</font>",
        ])
        
        right_content = "<br/>".join([
            f"<b><font size='9' color='#6B7280'>TO (VENDOR)</font></b>",
            f"<font size='11' color='#111827'>{po.vendor_name}</font>",
            f"<br/><b><font size='9' color='#6B7280'>EXPECTED DELIVERY</font></b>",
            f"<font size='11' color='#111827'>{delivery_str}</font>",
        ])
        
        info_table = Table(
            [[
                Paragraph(left_content, styles['Normal']),
                Paragraph(right_content, styles['Normal'])
            ]],
            colWidths=[3.5 * inch, 3.5 * inch]
        )
        info_table.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ]))
        
        story.append(info_table)
        story.append(Spacer(1, 20))
        
        # -- Items Section --
        story.append(Paragraph("ORDER ITEMS", style_section))
        
        # Table header
        table_data = [["#", "Product", "SKU", "Qty", "Unit Price", "Total"]]
        
        for idx, item in enumerate(items, 1):
            table_data.append([
                str(idx),
                item.product_title or "N/A",
                item.product_sku or "—",
                str(item.quantity),
                f"${float(item.unit_price or 0):,.2f}",
                f"${float(item.total_price or 0):,.2f}"
            ])
        
        col_widths = [0.4 * inch, 2.5 * inch, 1.0 * inch, 0.6 * inch, 1.0 * inch, 1.0 * inch]
        
        items_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        items_table.setStyle(TableStyle([
            # Header row
            ('BACKGROUND', (0, 0), (-1, 0), INDIGO),
            ('TEXTCOLOR', (0, 0), (-1, 0), WHITE),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 0), (-1, 0), 8),
            
            # Data rows
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
            ('TOPPADDING', (0, 1), (-1, -1), 6),
            ('TEXTCOLOR', (0, 1), (-1, -1), DARK),
            
            # Alternating row colors
            *[('BACKGROUND', (0, i), (-1, i), LIGHT_BG) 
              for i in range(2, len(table_data), 2)],
            
            # Borders
            ('LINEBELOW', (0, 0), (-1, 0), 1, INDIGO),
            ('LINEBELOW', (0, -1), (-1, -1), 1, BORDER_COLOR),
            
            # Alignment
            ('ALIGN', (0, 0), (0, -1), 'CENTER'),   # #
            ('ALIGN', (3, 0), (3, -1), 'CENTER'),    # Qty
            ('ALIGN', (4, 0), (-1, -1), 'RIGHT'),    # Prices
            
            # Grid
            ('LINEBELOW', (0, 1), (-1, -2), 0.5, BORDER_COLOR),
        ]))
        
        story.append(items_table)
        story.append(Spacer(1, 16))
        
        # -- Summary --
        summary_data = [
            ["", "", "", "", 
             Paragraph("Total Items:", style_total_label),
             Paragraph(str(po.total_items), style_total_label)],
            ["", "", "", "",
             Paragraph("Total Quantity:", style_total_label),
             Paragraph(f"{po.total_quantity} units", style_total_label)],
            ["", "", "", "",
             Paragraph("Total Cost:", style_total_label),
             Paragraph(f"${float(po.total_cost or 0):,.2f}", style_total_value)],
        ]
        
        summary_table = Table(summary_data, colWidths=col_widths)
        summary_table.setStyle(TableStyle([
            ('ALIGN', (4, 0), (-1, -1), 'RIGHT'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LINEABOVE', (4, 0), (-1, 0), 1, BORDER_COLOR),
        ]))
        
        story.append(summary_table)
        
        # -- Notes --
        if po.notes:
            story.append(Spacer(1, 20))
            story.append(Paragraph("NOTES", style_section))
            story.append(Paragraph(po.notes, styles['Normal']))
        
        # -- Footer --
        story.append(Spacer(1, 40))
        story.append(HRFlowable(
            width="100%", thickness=0.5, color=BORDER_COLOR,
            spaceBefore=0, spaceAfter=8
        ))
        story.append(Paragraph(
            "Generated by Predix — AI-Powered Inventory Intelligence | usepredix.com",
            style_footer
        ))
        story.append(Paragraph(
            "Stop guessing reorder quantities. Get AI-powered recommendations.",
            style_footer
        ))
        
        # ---- Build PDF ----
        doc.build(story)
        
        print(f"📄 PDF generated: {pdf_path}")
        return pdf_path
    
    def generate_public_po_pdf(self, share_token: str) -> Optional[str]:
        """
        Generate PDF for public share page (no auth).
        
        Args:
            share_token: The share token from the URL
            
        Returns:
            Path to PDF file, or None if token invalid/expired
        """
        po = self.db.query(PurchaseOrder).filter(
            PurchaseOrder.share_token == share_token
        ).first()
        
        if not po:
            return None
        
        # Check expiry
        if po.share_expires_at and po.share_expires_at < datetime.utcnow():
            return None
        
        return self.generate_po_pdf(str(po.id))