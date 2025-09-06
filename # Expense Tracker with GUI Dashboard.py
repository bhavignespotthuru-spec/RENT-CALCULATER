# Expense Tracker with GUI Dashboard
# A comprehensive expense tracking application with visual analytics

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import json
import csv
from datetime import datetime, timedelta, date
from typing import List, Dict, Any
import calendar
import os

# Optional imports for enhanced features
try:
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.figure import Figure
    import numpy as np
    MATPLOTLIB_AVAILABLE = True
    plt.style.use('default')
except ImportError:
    MATPLOTLIB_AVAILABLE = False

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

class ExpenseDatabase:
    """Handle all database operations for expenses"""
    
    def __init__(self, db_file="expenses.db"):
        self.db_file = db_file
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        
        # Create expenses table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                amount REAL NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                payment_method TEXT DEFAULT 'Cash',
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create categories table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                color TEXT DEFAULT '#3498db',
                icon TEXT DEFAULT '💰'
            )
        ''')
        
        # Create budgets table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                month INTEGER NOT NULL,
                year INTEGER NOT NULL,
                UNIQUE(category, month, year)
            )
        ''')
        
        # Insert default categories if table is empty
        cursor.execute("SELECT COUNT(*) FROM categories")
        if cursor.fetchone()[0] == 0:
            default_categories = [
                ('Food & Dining', '#e74c3c', '🍕'),
                ('Transportation', '#f39c12', '🚗'),
                ('Shopping', '#9b59b6', '🛍️'),
                ('Entertainment', '#e67e22', '🎬'),
                ('Bills & Utilities', '#34495e', '💡'),
                ('Healthcare', '#1abc9c', '🏥'),
                ('Education', '#3498db', '📚'),
                ('Travel', '#2ecc71', '✈️'),
                ('Other', '#95a5a6', '📦')
            ]
            
            cursor.executemany(
                "INSERT INTO categories (name, color, icon) VALUES (?, ?, ?)",
                default_categories
            )
        
        conn.commit()
        conn.close()
    
    def add_expense(self, amount, description, category, expense_date, payment_method='Cash', notes=''):
        """Add a new expense to the database"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO expenses (amount, description, category, date, payment_method, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (amount, description, category, expense_date, payment_method, notes))
        
        expense_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return expense_id
    
    def get_expenses(self, start_date=None, end_date=None, category=None):
        """Get expenses with optional filters"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        
        query = "SELECT * FROM expenses WHERE 1=1"
        params = []
        
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
        
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
        
        if category:
            query += " AND category = ?"
            params.append(category)
        
        query += " ORDER BY date DESC"
        
        cursor.execute(query, params)
        expenses = cursor.fetchall()
        conn.close()
        return expenses
    
    def get_categories(self):
        """Get all categories"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        cursor.execute("SELECT name, color, icon FROM categories ORDER BY name")
        categories = cursor.fetchall()
        conn.close()
        return categories
    
    def add_category(self, name, color='#3498db', icon='💰'):
        """Add a new category"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO categories (name, color, icon) VALUES (?, ?, ?)", (name, color, icon))
            conn.commit()
            conn.close()
            return True
        except sqlite3.IntegrityError:
            conn.close()
            return False
    
    def delete_expense(self, expense_id):
        """Delete an expense"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        conn.commit()
        conn.close()
    
    def get_expense_summary(self, start_date=None, end_date=None):
        """Get expense summary statistics"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        
        # Total expenses
        query = "SELECT SUM(amount), COUNT(*) FROM expenses WHERE 1=1"
        params = []
        
        if start_date:
            query += " AND date >= ?"
            params.append(start_date)
        
        if end_date:
            query += " AND date <= ?"
            params.append(end_date)
        
        cursor.execute(query, params)
        total_amount, total_count = cursor.fetchone()
        
        # Category breakdown
        query = "SELECT category, SUM(amount), COUNT(*) FROM expenses WHERE 1=1"
        if start_date:
            query += " AND date >= ?"
        if end_date:
            query += " AND date <= ?"
        query += " GROUP BY category ORDER BY SUM(amount) DESC"
        
        cursor.execute(query, params)
        category_breakdown = cursor.fetchall()
        
        # Monthly breakdown
        query = """
            SELECT strftime('%Y-%m', date) as month, SUM(amount)
            FROM expenses WHERE 1=1
        """
        if start_date:
            query += " AND date >= ?"
        if end_date:
            query += " AND date <= ?"
        query += " GROUP BY month ORDER BY month"
        
        cursor.execute(query, params)
        monthly_breakdown = cursor.fetchall()
        
        conn.close()
        
        return {
            'total_amount': total_amount or 0,
            'total_count': total_count or 0,
            'category_breakdown': category_breakdown or [],
            'monthly_breakdown': monthly_breakdown or []
        }
    
    def set_budget(self, category, amount, month, year):
        """Set budget for a category"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO budgets (category, amount, month, year)
            VALUES (?, ?, ?, ?)
        ''', (category, amount, month, year))
        conn.commit()
        conn.close()
    
    def get_budget_status(self, month, year):
        """Get budget vs actual spending comparison"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        
        # Get budgets for the month
        cursor.execute("SELECT category, amount FROM budgets WHERE month = ? AND year = ?", (month, year))
        budgets = dict(cursor.fetchall())
        
        # Get actual spending for the month
        start_date = f"{year}-{month:02d}-01"
        if month == 12:
            end_date = f"{year + 1}-01-01"
        else:
            end_date = f"{year}-{month + 1:02d}-01"
        
        cursor.execute('''
            SELECT category, SUM(amount) 
            FROM expenses 
            WHERE date >= ? AND date < ?
            GROUP BY category
        ''', (start_date, end_date))
        
        actual_spending = dict(cursor.fetchall())
        
        conn.close()
        
        budget_status = {}
        for category, budget_amount in budgets.items():
            actual_amount = actual_spending.get(category, 0)
            budget_status[category] = {
                'budget': budget_amount,
                'actual': actual_amount,
                'remaining': budget_amount - actual_amount,
                'percentage': (actual_amount / budget_amount * 100) if budget_amount > 0 else 0
            }
        
        return budget_status

class ExpenseTrackerGUI:
    """Main GUI application for expense tracking"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("💰 Expense Tracker Dashboard")
        self.root.geometry("1400x900")
        self.root.configure(bg='#f8f9fa')
        
        # Initialize database
        self.db = ExpenseDatabase()
        
        # Style configuration
        self.setup_styles()
        
        # Setup GUI
        self.setup_gui()
        
        # Load initial data
        self.refresh_dashboard()
    
    def setup_styles(self):
        """Configure ttk styles"""
        self.style = ttk.Style()
        
        # Configure styles
        self.style.configure('Title.TLabel', font=('Arial', 16, 'bold'), background='#f8f9fa')
        self.style.configure('Heading.TLabel', font=('Arial', 12, 'bold'), background='#f8f9fa')
        self.style.configure('Card.TFrame', relief='solid', borderwidth=1, background='white')
    
    def setup_gui(self):
        """Setup the main GUI interface"""
        # Create main container
        main_container = ttk.Frame(self.root)
        main_container.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Create notebook for tabs
        self.notebook = ttk.Notebook(main_container)
        self.notebook.pack(fill='both', expand=True)
        
        # Create tabs
        self.setup_dashboard_tab()
        self.setup_add_expense_tab()
        self.setup_expenses_tab()
        self.setup_analytics_tab()
        self.setup_budget_tab()
        self.setup_settings_tab()
    
    def setup_dashboard_tab(self):
        """Setup the main dashboard tab"""
        dashboard_frame = ttk.Frame(self.notebook)
        self.notebook.add(dashboard_frame, text="📊 Dashboard")
        
        # Title
        title_frame = ttk.Frame(dashboard_frame)
        title_frame.pack(fill='x', padx=20, pady=(20, 10))
        
        ttk.Label(title_frame, text="💰 Expense Tracker Dashboard", 
                 style='Title.TLabel').pack(side='left')
        
        refresh_btn = ttk.Button(title_frame, text="🔄 Refresh", command=self.refresh_dashboard)
        refresh_btn.pack(side='right')
        
        # Summary cards container
        cards_container = ttk.Frame(dashboard_frame)
        cards_container.pack(fill='x', padx=20, pady=10)
        
        # Summary cards
        self.setup_summary_cards(cards_container)
        
        # Charts container
        if MATPLOTLIB_AVAILABLE:
            self.setup_dashboard_charts(dashboard_frame)
        else:
            self.setup_text_summary(dashboard_frame)
    
    def setup_summary_cards(self, parent):
        """Setup summary cards for the dashboard"""
        # This Month Card
        self.thismonth_card = ttk.LabelFrame(parent, text="This Month")
        self.thismonth_card.grid(row=0, column=0, padx=10, pady=5, sticky='ew')
        
        self.thismonth_amount = ttk.Label(self.thismonth_card, text="$0.00", 
                                         font=('Arial', 20, 'bold'), foreground='#e74c3c')
        self.thismonth_amount.pack(pady=10)
        
        self.thismonth_count = ttk.Label(self.thismonth_card, text="0 transactions")
        self.thismonth_count.pack(pady=(0, 10))
        
        # Last Month Card
        self.lastmonth_card = ttk.LabelFrame(parent, text="Last Month")
        self.lastmonth_card.grid(row=0, column=1, padx=10, pady=5, sticky='ew')
        
        self.lastmonth_amount = ttk.Label(self.lastmonth_card, text="$0.00", 
                                         font=('Arial', 20, 'bold'), foreground='#f39c12')
        self.lastmonth_amount.pack(pady=10)
        
        self.lastmonth_count = ttk.Label(self.lastmonth_card, text="0 transactions")
        self.lastmonth_count.pack(pady=(0, 10))
        
        # Total Card
        self.total_card = ttk.LabelFrame(parent, text="All Time")
        self.total_card.grid(row=0, column=2, padx=10, pady=5, sticky='ew')
        
        self.total_amount = ttk.Label(self.total_card, text="$0.00", 
                                     font=('Arial', 20, 'bold'), foreground='#9b59b6')
        self.total_amount.pack(pady=10)
        
        self.total_count = ttk.Label(self.total_card, text="0 transactions")
        self.total_count.pack(pady=(0, 10))
        
        # Configure grid weights
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_columnconfigure(1, weight=1)
        parent.grid_columnconfigure(2, weight=1)
    
    def setup_dashboard_charts(self, parent):
        """Setup dashboard charts using matplotlib"""
        charts_frame = ttk.LabelFrame(parent, text="Visual Analytics")
        charts_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Create matplotlib figure
        self.dashboard_fig = Figure(figsize=(14, 6), facecolor='white')
        
        # Create subplots
        self.category_ax = self.dashboard_fig.add_subplot(131)
        self.monthly_ax = self.dashboard_fig.add_subplot(132)
        self.trend_ax = self.dashboard_fig.add_subplot(133)
        
        # Create canvas
        self.dashboard_canvas = FigureCanvasTkAgg(self.dashboard_fig, charts_frame)
        self.dashboard_canvas.get_tk_widget().pack(fill='both', expand=True, padx=10, pady=10)
    
    def setup_text_summary(self, parent):
        """Setup text-based summary when matplotlib is not available"""
        summary_frame = ttk.LabelFrame(parent, text="Summary Analytics")
        summary_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        # Text widget for summary
        self.summary_text = tk.Text(summary_frame, height=15, font=('Consolas', 10), 
                                   wrap='word', bg='#f8f9fa', relief='flat')
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(summary_frame, orient='vertical', command=self.summary_text.yview)
        self.summary_text.configure(yscrollcommand=scrollbar.set)
        
        # Pack text widget and scrollbar
        self.summary_text.pack(side='left', fill='both', expand=True, padx=10, pady=10)
        scrollbar.pack(side='right', fill='y', pady=10)
    
    def setup_add_expense_tab(self):
        """Setup the add expense tab"""
        add_frame = ttk.Frame(self.notebook)
        self.notebook.add(add_frame, text="➕ Add Expense")
        
        # Main container
        main_container = ttk.Frame(add_frame)
        main_container.pack(expand=True, fill='both', padx=50, pady=50)
        
        # Title
        ttk.Label(main_container, text="Add New Expense", style='Title.TLabel').pack(pady=(0, 30))
        
        # Form frame
        form_frame = ttk.LabelFrame(main_container, text="Expense Details", padding=20)
        form_frame.pack(fill='x', pady=10)
        
        # Amount
        ttk.Label(form_frame, text="Amount ($):").grid(row=0, column=0, sticky='w', pady=5)
        self.amount_var = tk.StringVar()
        amount_entry = ttk.Entry(form_frame, textvariable=self.amount_var, font=('Arial', 12), width=20)
        amount_entry.grid(row=0, column=1, sticky='w', padx=10, pady=5)
        amount_entry.focus()
        
        # Description
        ttk.Label(form_frame, text="Description:").grid(row=1, column=0, sticky='w', pady=5)
        self.description_var = tk.StringVar()
        description_entry = ttk.Entry(form_frame, textvariable=self.description_var, font=('Arial', 12), width=40)
        description_entry.grid(row=1, column=1, sticky='w', padx=10, pady=5)
        
        # Category
        ttk.Label(form_frame, text="Category:").grid(row=2, column=0, sticky='w', pady=5)
        self.category_var = tk.StringVar()
        self.category_combo = ttk.Combobox(form_frame, textvariable=self.category_var, width=25)
        self.category_combo.grid(row=2, column=1, sticky='w', padx=10, pady=5)
        self.update_categories()
        
        # Date
        ttk.Label(form_frame, text="Date:").grid(row=3, column=0, sticky='w', pady=5)
        self.date_var = tk.StringVar(value=date.today().strftime('%Y-%m-%d'))
        date_entry = ttk.Entry(form_frame, textvariable=self.date_var, font=('Arial', 12), width=20)
        date_entry.grid(row=3, column=1, sticky='w', padx=10, pady=5)
        
        # Payment Method
        ttk.Label(form_frame, text="Payment Method:").grid(row=4, column=0, sticky='w', pady=5)
        self.payment_var = tk.StringVar(value="Cash")
        payment_combo = ttk.Combobox(form_frame, textvariable=self.payment_var, 
                                   values=["Cash", "Credit Card", "Debit Card", "Bank Transfer", "Other"])
        payment_combo.grid(row=4, column=1, sticky='w', padx=10, pady=5)
        
        # Notes
        ttk.Label(form_frame, text="Notes:").grid(row=5, column=0, sticky='nw', pady=5)
        self.notes_text = tk.Text(form_frame, height=3, width=40, font=('Arial', 10))
        self.notes_text.grid(row=5, column=1, sticky='w', padx=10, pady=5)
        
        # Buttons
        button_frame = ttk.Frame(main_container)
        button_frame.pack(fill='x', pady=20)
        
        add_button = ttk.Button(button_frame, text="💰 Add Expense", command=self.add_expense)
        add_button.pack(side='left', padx=5)
        
        clear_button = ttk.Button(button_frame, text="🗑️ Clear Form", command=self.clear_form)
        clear_button.pack(side='left', padx=5)
        
        # Quick add buttons
        quick_frame = ttk.LabelFrame(main_container, text="Quick Add", padding=10)
        quick_frame.pack(fill='x', pady=10)
        
        quick_amounts = [5, 10, 20, 50, 100]
        for amount in quick_amounts:
            btn = ttk.Button(quick_frame, text=f"${amount}", 
                           command=lambda a=amount: self.quick_add_amount(a))
            btn.pack(side='left', padx=5)
    
    def setup_expenses_tab(self):
        """Setup the expenses list tab"""
        expenses_frame = ttk.Frame(self.notebook)
        self.notebook.add(expenses_frame, text="📋 Expenses")
        
        # Controls frame
        controls_frame = ttk.Frame(expenses_frame)
        controls_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(controls_frame, text="Filter by Category:").pack(side='left', padx=5)
        
        self.filter_category_var = tk.StringVar(value="All")
        filter_combo = ttk.Combobox(controls_frame, textvariable=self.filter_category_var, width=20)
        filter_combo.pack(side='left', padx=5)
        filter_combo.bind('<<ComboboxSelected>>', lambda e: self.refresh_expenses_list())
        
        ttk.Button(controls_frame, text="🔄 Refresh", command=self.refresh_expenses_list).pack(side='left', padx=5)
        ttk.Button(controls_frame, text="📤 Export CSV", command=self.export_expenses).pack(side='left', padx=5)
        ttk.Button(controls_frame, text="🗑️ Delete Selected", command=self.delete_selected_expense).pack(side='right', padx=5)
        
        # Expenses treeview
        tree_frame = ttk.Frame(expenses_frame)
        tree_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        columns = ('ID', 'Date', 'Amount', 'Description', 'Category', 'Payment', 'Notes')
        self.expenses_tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=20)
        
        # Define headings and column widths
        self.expenses_tree.heading('ID', text='ID')
        self.expenses_tree.heading('Date', text='Date')
        self.expenses_tree.heading('Amount', text='Amount')
        self.expenses_tree.heading('Description', text='Description')
        self.expenses_tree.heading('Category', text='Category')
        self.expenses_tree.heading('Payment', text='Payment')
        self.expenses_tree.heading('Notes', text='Notes')
        
        self.expenses_tree.column('ID', width=50)
        self.expenses_tree.column('Date', width=100)
        self.expenses_tree.column('Amount', width=100)
        self.expenses_tree.column('Description', width=200)
        self.expenses_tree.column('Category', width=150)
        self.expenses_tree.column('Payment', width=120)
        self.expenses_tree.column('Notes', width=200)
        
        # Scrollbars
        v_scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.expenses_tree.yview)
        h_scrollbar = ttk.Scrollbar(tree_frame, orient='horizontal', command=self.expenses_tree.xview)
        
        self.expenses_tree.configure(yscrollcommand=v_scrollbar.set, xscrollcommand=h_scrollbar.set)
        
        # Pack treeview and scrollbars
        self.expenses_tree.pack(side='left', fill='both', expand=True)
        v_scrollbar.pack(side='right', fill='y')
        h_scrollbar.pack(side='bottom', fill='x')
    
    def setup_analytics_tab(self):
        """Setup the analytics tab"""
        analytics_frame = ttk.Frame(self.notebook)
        self.notebook.add(analytics_frame, text="📈 Analytics")
        
        # Basic stats frame
        stats_frame = ttk.LabelFrame(analytics_frame, text="Expense Statistics", padding=10)
        stats_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        self.analytics_text = tk.Text(stats_frame, font=('Consolas', 10), wrap='word')
        
        # Scrollbar for text
        analytics_scrollbar = ttk.Scrollbar(stats_frame, orient='vertical', command=self.analytics_text.yview)
        self.analytics_text.configure(yscrollcommand=analytics_scrollbar.set)
        
        self.analytics_text.pack(side='left', fill='both', expand=True)
        analytics_scrollbar.pack(side='right', fill='y')
        
        # Update button
        ttk.Button(stats_frame, text="🔄 Update Statistics", command=self.update_analytics).pack(side='bottom', pady=10)
    
    def setup_budget_tab(self):
        """Setup the budget management tab"""
        budget_frame = ttk.Frame(self.notebook)
        self.notebook.add(budget_frame, text="💼 Budget")
        
        # Budget controls
        controls_frame = ttk.LabelFrame(budget_frame, text="Budget Management", padding=10)
        controls_frame.pack(fill='x', padx=20, pady=10)
        
        # Month/Year selection
        ttk.Label(controls_frame, text="Month:").grid(row=0, column=0, sticky='w', padx=5)
        self.budget_month_var = tk.StringVar(value=str(datetime.now().month))
        month_spin = ttk.Spinbox(controls_frame, from_=1, to=12, textvariable=self.budget_month_var, width=5)
        month_spin.grid(row=0, column=1, padx=5)
        
        ttk.Label(controls_frame, text="Year:").grid(row=0, column=2, sticky='w', padx=5)
        self.budget_year_var = tk.StringVar(value=str(datetime.now().year))
        year_spin = ttk.Spinbox(controls_frame, from_=2020, to=2030, textvariable=self.budget_year_var, width=8)
        year_spin.grid(row=0, column=3, padx=5)
        
        ttk.Button(controls_frame, text="🔄 Load Budget", command=self.load_budget_status).grid(row=0, column=4, padx=10)
        
        # Budget display
        self.budget_text = tk.Text(budget_frame, height=20, font=('Consolas', 10))
        budget_scrollbar = ttk.Scrollbar(budget_frame, orient='vertical', command=self.budget_text.yview)
        self.budget_text.configure(yscrollcommand=budget_scrollbar.set)
        
        self.budget_text.pack(side='left', fill='both', expand=True, padx=20, pady=10)
        budget_scrollbar.pack(side='right', fill='y', pady=10)
    
    def setup_settings_tab(self):
        """Setup the settings tab"""
        settings_frame = ttk.Frame(self.notebook)
        self.notebook.add(settings_frame, text="⚙️ Settings")
        
        # Categories management
        categories_frame = ttk.LabelFrame(settings_frame, text="Manage Categories", padding=10)
        categories_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Label(categories_frame, text="Add New Category:").grid(row=0, column=0, sticky='w', pady=5)
        self.new_category_var = tk.StringVar()
        new_cat_entry = ttk.Entry(categories_frame, textvariable=self.new_category_var, width=30)
        new_cat_entry.grid(row=0, column=1, padx=10, pady=5)
        
        ttk.Button(categories_frame, text="Add Category", command=self.add_new_category).grid(row=0, column=2, padx=10)
        
        # Data management
        data_frame = ttk.LabelFrame(settings_frame, text="Data Management", padding=10)
        data_frame.pack(fill='x', padx=20, pady=10)
        
        ttk.Button(data_frame, text="📤 Export All Data", command=self.export_all_data).pack(side='left', padx=5)
        ttk.Button(data_frame, text="📥 Import Data", command=self.import_data).pack(side='left', padx=5)
        ttk.Button(data_frame, text="🔄 Backup Database", command=self.backup_database).pack(side='left', padx=5)
    
    def update_categories(self):
        """Update category dropdown with current categories"""
        categories = self.db.get_categories()
        category_names = [cat[0] for cat in categories]
        self.category_combo['values'] = category_names
        
        # Update filter combo if it exists
        if hasattr(self, 'filter_category_var'):
            filter_combo = None
            # Find the filter combo widget
            for child in self.root.winfo_children():
                if hasattr(child, 'winfo_children'):
                    for widget in child.winfo_children():
                        if isinstance(widget, ttk.Combobox) and widget.cget('textvariable') == str(self.filter_category_var):
                            filter_combo = widget
                            break
            
            if filter_combo:
                filter_combo['values'] = ['All'] + category_names
    
    def add_expense(self):
        """Add a new expense"""
        try:
            amount = float(self.amount_var.get())
            description = self.description_var.get().strip()