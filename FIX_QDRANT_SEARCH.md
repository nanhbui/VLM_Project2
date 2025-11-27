# Fix: Qdrant Search AttributeError

## Problem

```
Qdrant search failed: 'QdrantClient' object has no attribute 'search'
```

This means the `qdrant-client` package wasn't upgraded to v1.12+.

## Solution (Quick Fix)

### Option 1: Upgrade qdrant-client

```bash
# Upgrade to latest compatible version
pip install --upgrade 'qdrant-client>=1.12.0,<2.0.0'
```

### Option 2: Reinstall requirements

```bash
# Reinstall all requirements with updated versions
pip install -r requirements.txt --upgrade
```

### Option 3: Use the fix script

```bash
./fix_qdrant_version.sh
```

---

## Verify the Fix

```bash
# Check installed version
pip show qdrant-client

# Should show: Version: 1.12.1 or higher
```

## Test It

```bash
# Quick API test
python test_qdrant_api.py
```

Expected output:
```
✓ Search works! Found 3 results
  1. Premium Mineral Water - Score: 0.xxx
  2. Sparkling Water - Lemon - Score: 0.xxx
  3. Coconut Water - Organic - Score: 0.xxx
```

---

## Then Restart Consumer

```bash
# Now this should work
python -m consumer.main
```

---

## Root Cause

The `qdrant-client` in your virtual environment is still v1.7.0 (old), but `requirements.txt` was updated to v1.12.1.

**Why:** The virtual environment needs to be updated explicitly.

**Fix:** Run `pip install --upgrade qdrant-client`
