#    Copyright (C) 2020  Dustin Etts
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.

#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.

#    You should have received a copy of the GNU General Public License
#    along with this program.  If not, see <https://www.gnu.org/licenses/>.
#from defineIdentities import Identity
#from polariAI.defineConcepts import Concept
#from polariAI.defineMemories import Mem
#from defineExecutables import Executable
#from polariFiles.managedFolders import managedFolder
#from polariFrontendManagement.managedApp import managedApp

from polariFiles.managedFiles import managedFile
from polariFiles.dataChannels import *
from sqlite3 import Error
import os, json, sqlite3, sys, time

from polariDBmanagement.db_adapter import make_adapter
from polariDBmanagement.keydb_cache import get_cache


def _db_log_verbose():
    """mlb-5: POLARI_DB_LOG=verbose restores the per-field [DB-Save]
    stream; default is quiet (the verbose stream was a measurable
    chunk of the 15-25 min cold seed). Warnings/errors always print."""
    return (os.environ.get('POLARI_DB_LOG') or 'quiet') \
        .strip().lower() == 'verbose'

DBtypesList = ['Polari', 'App', 'Test']
DBstatuses = ['UnInitialized Tables', 'Finalized DB']

class managedDatabase(managedFile):
    #Creates an anonymous Database, used only when looking to load a pre-existing Database
    @treeObjectInit
    def __init__(self, name=None, manager=None, DBurl=None, DBtype=None, tables=[], inRAM=False):
            managedFile.__init__(self, name=name, extension='db')
            if(DBtype in DBtypesList or DBtype == None):
                self.DBtype = DBtype
            else:
                logging.warning('Entered an invalid Database Type')
            self.tables = tables
            self.DBstatus = ['UnInitialized DB']
            self.isRemote = None

    @property
    def adapter(self):
        """Dialect adapter (sqlite | mariadb, per database.type). Lazy so
        it picks up Path/name set after construction; cached per DB."""
        cached = self.__dict__.get('_adapter')
        if cached is None:
            cached = make_adapter(dbName=self.name, dbDir=self.Path)
            self.__dict__['_adapter'] = cached
        return cached

    @property
    def cache(self):
        """Table cache (no-op unless CACHE_BACKEND=keydb)."""
        return get_cache()

    @property
    def instanceScope(self):
        """Multi-instance shared-DB scope ('' = off, the default).

        When POLARI_SHARED_OBJECT_DB is truthy, several Polari
        instances share ONE set of object tables in one schema:
        every row carries an indexed `_instance_id` column stamped
        from POLARI_INSTANCE_ID, primary keys become composite
        (pk, _instance_id) so instances can never clobber each
        other, and every read/delete is scoped to this instance's
        rows. Off → behavior is byte-identical to the historical
        schema-per-instance mode."""
        cached = self.__dict__.get('_instanceScope')
        if cached is None:
            import os
            shared = os.environ.get(
                'POLARI_SHARED_OBJECT_DB', '').strip().lower()
            if shared in ('1', 'true', 'yes', 'on'):
                cached = (os.environ.get('POLARI_INSTANCE_ID')
                          or 'a').strip() or 'a'
            else:
                cached = ''
            self.__dict__['_instanceScope'] = cached
        return cached

    @property
    def isleLedger(self):
        """Submersible isles (polariSubmersion/ledger.py): the change record, or None (the default: POLARI_ISLE_NAME
        unset, and every save is byte for byte what it was).  With the name set but the marks incomplete it raises
        Refused, every time: nothing is saved on an isle that is only half turned on."""
        if '_isleLedger' not in self.__dict__:
            from polariSubmersion.ledger import Ledger, Refused
            try:
                self.__dict__['_isleLedger'] = Ledger.from_env()
            except Refused as e:
                self.__dict__['_isleLedger'] = e
        ledger = self.__dict__['_isleLedger']
        if isinstance(ledger, Exception):
            raise ledger
        return ledger

    def _trackedBy(self, className):
        ledger = self.isleLedger
        return ledger if ledger is not None and ledger.tracks(className) else None

    def _scopedCacheTable(self, tableName):
        """Cache key namespace: shared tables cache per instance."""
        scope = self.instanceScope
        return f'{tableName}@{scope}' if scope else tableName

    def setExtension(self, fileExtension):
        if(fileExtensions.__contains__(fileExtension)):
            logging.warning('Entered a valid file extension, but instantiated using the wrong object, should be a managedFile.')
        elif(picExtensions.__contains__(fileExtension)):
            logging.warning('Entered a valid image file, but instantiated using the wrong object, should be a managedimage.')
        elif(dataBaseExtensions.__contains__(fileExtension)):
            self.extension = fileExtension
        elif(dataCommsExtensions.__contains__(fileExtension)):
            logging.warning('Entered a valid file extension meant for data transmissions, but instantiated using the wrong object, should be a dataComms object.')
        elif(executableExtensions.__contains__(fileExtension)):
            logging.warning('Entered an invalid or unhandled file Extension.')
        else:
            logging.warning('Entered an invalid or unhandled file Extension.')

    def validateInitParameters(self, name, isRemote, DBurl, DBfile, DBtype, tables):
        #This is the case where a new Database of a particular type is being defined.
        if(isinstance(name, str) and isinstance(DBtype, str) and isinstance(tables, list)):
            if(DBtypesList.__contains__(DBtype)):
                if(DBtype == 'Polari'):
                    return (True, 'Polari')
                elif(DBtype == 'LocalApp'):
                    return (True, 'LocalApp')
                elif(DBtype == 'Test'):
                    return (True, 'Test')
                return (False, 'Invalid Entries for name, Database Type, or Table Rows.')
        elif(name==None and isRemote==False and DBurl==None and DBtype==None and tables==[]):
            #This is the case where a blank DB instance is defined so that data can be loaded to it later.
            if(DBfile==None):
                print('Generated a Placeholder Database Instance.')
                return (True, 'Placeholder')
            elif(isinstance(DBfile, str)):
                print('Load the DB from a DB file.')
                return (True, 'Awaiting Load From File Command.')
        else:
            return (False, 'Invalid Entry Format.  Either use Default (No Parameter) and then load the DB, '
            +'or enter only the DB file name to load it, or enter the DB name and a valid type as strings.')

    def createDatabase(self):
        self.createFile()

    def saveInstanceInDB(self, passedInstance):
        """Persist instance to DB. Returns True on success, False if skipped/failed."""
        className = str(type(passedInstance).__name__)
        if _db_log_verbose():
            print(f'[DB-Save] saveInstanceInDB called for {className}, tables={self.tables}', flush=True)
        if className not in self.tables:
            if _db_log_verbose():
                print(f'[DB-Save] SKIP: {className} not in self.tables', flush=True)
            return False
        # DB-serializable types
        serializableTypes = (str, int, float, bool, bytes, type(None))
        # Get actual table columns from the DB schema
        dbConnection = self.adapter.connect()
        dbCursor = dbConnection.cursor()
        from polariSubmersion.ledger import Refused
        try:
            ledger = self._trackedBy(className)
            if ledger is not None:
                ledger.ensure(dbConnection, self.adapter, className)
        except Refused as e:
            print(f'[DB-Save] REFUSED {className}: {e}', flush=True)
            dbConnection.close()
            return False
        tableColumns = self.adapter.tableColumns(dbConnection, className)
        if _db_log_verbose():
            print(f'[DB-Save] Table columns for {className}: {tableColumns}', flush=True)
        # Collect only attributes that match table columns and are serializable
        rowList = []
        valueList = []
        classInfoDict = passedInstance.__dict__
        if _db_log_verbose():
            print(f'[DB-Save] Instance __dict__ keys: {list(classInfoDict.keys())}', flush=True)
        for colName in tableColumns:
            if colName in ('_branch_path', '_instance_id'):
                continue  # handled separately below — a reloaded
                # instance carries _instance_id as a plain attribute,
                # but the CURRENT scope is authoritative (and it must
                # never be emitted twice)
            if colName in classInfoDict:
                value = classInfoDict[colName]
                if value is None or value == []:
                    if _db_log_verbose():
                        print(f'[DB-Save]   {colName}: skipped (None or empty)', flush=True)
                    continue
                # Convert lists/dicts to JSON strings
                if isinstance(value, (list, dict)):
                    import json
                    value = json.dumps(value, default=str)
                elif not isinstance(value, serializableTypes):
                    value = str(value)
                rowList.append(colName)
                valueList.append(value)
                if _db_log_verbose():
                    print(f'[DB-Save]   {colName}: {repr(value)[:80]}', flush=True)
            else:
                if _db_log_verbose():
                    print(f'[DB-Save]   {colName}: NOT in instance __dict__', flush=True)
        # Shared-DB mode: stamp whose row this is (never guessed).
        scope = self.instanceScope
        if scope:
            if '_instance_id' in tableColumns:
                rowList.append('_instance_id')
                valueList.append(scope)
            else:
                print(f'[DB-Save] WARNING: shared mode on but '
                      f'{className} lacks _instance_id — row saved '
                      'unscoped (table predates shared mode; recreate '
                      'or ALTER it)', flush=True)
        # Add _branch_path if the table supports it
        if '_branch_path' in tableColumns:
            try:
                if className in self.manager.objectTypingDict:
                    polyTypedObj = self.manager.objectTypingDict[className]
                    treePath = polyTypedObj.serializeTreePath(passedInstance)
                    if treePath is not None:
                        rowList.append('_branch_path')
                        valueList.append(treePath)
            except Exception:
                pass
        if len(rowList) == 0:
            if _db_log_verbose():
                print(f'[DB-Save] SKIP: no columns to save for {className}', flush=True)
            return False
        if ledger is not None:
            # the change record shares the row's transaction: both commit, or neither
            try:
                rowList, valueList = ledger.track_row(dbCursor, self.adapter, className, rowList, valueList,
                                                      tableColumns, scope)
            except Refused as e:
                print(f'[DB-Save] REFUSED {className}: {e}', flush=True)
                dbConnection.rollback()
                dbConnection.close()
                return False
        # Upsert-by-primary-key to handle re-persisting on restart
        commandString = self.adapter.replaceSQL(className, rowList)
        valueTuple = tuple(valueList)
        if _db_log_verbose():
            print(f'[DB-Save] SQL: {commandString}', flush=True)
        if _db_log_verbose():
            print(f'[DB-Save] Values: {valueTuple[:3]}...', flush=True)
        try:
            dbCursor.execute(commandString, valueTuple)
            dbConnection.commit()
            if _db_log_verbose():
                print(f'[DB-Save] SUCCESS: saved {className} instance', flush=True)
            dbConnection.close()
            self.cache.invalidateTable(
                self.name, self._scopedCacheTable(className))
            self._recordCleanSave(className)
            return True
        except Exception as e:
            print(f'[DB-Save] INSERT failed for {className}: {e}', flush=True)
            dbConnection.close()
            if ledger is not None:
                # the OOPS retry writes the row without its change record: for a tracked class that would be a
                # change no other isle ever hears of, so the save fails loudly instead
                print(f'[DB-Save] {className} is tracked by the isle ledger: no schema-stability retry', flush=True)
                return False
            # Schema-stability OOPS path: capture the payload, record
            # the deviation, destabilize, adapt (widen the named column
            # or coerce), retry — never silent data loss.
            return self._handleSaveMismatch(className, rowList,
                                            valueList, e)

    def saveClassBatch(self, className, instances, treePathIndex=None):
        """mlb-5b: persist ALL of one class's instances in ONE
        transaction — DELETE (scoped) + executemany REPLACE with a
        uniform full-column row shape. REPLACE sets unnamed columns
        NULL anyway, so full-column-with-NULLs is byte-equivalent to
        the per-row subset writes; the win is one connect/commit/
        fsync per CLASS instead of per ROW (measured 2758s -> the
        whole point of this method).

        Returns (ok, rowsWritten, error). ok=False means the caller
        MUST fall back to the row-by-row path (which carries the
        schema-stability OOPS adaptation) — never silent loss."""
        if className not in self.tables:
            return (False, 0, 'no table')
        try:
            dbConnection = self.adapter.connect()
            dbCursor = dbConnection.cursor()
            ledger = self._trackedBy(className)
            if ledger is not None:
                ledger.ensure(dbConnection, self.adapter, className)
            tableColumns = self.adapter.tableColumns(dbConnection,
                                                     className)
        except Exception as e:
            return (False, 0, f'{type(e).__name__}: {e}')
        allCols, rows = self._buildClassRows(className, instances,
                                             tableColumns,
                                             treePathIndex=treePathIndex)
        try:
            self._writeClassBatch(dbCursor, className, allCols, rows)
            dbConnection.commit()
            dbConnection.close()
            self.cache.invalidateTable(
                self.name, self._scopedCacheTable(className))
            self._recordCleanSave(className)
            return (True, len(rows), '')
        except Exception as e:
            try:
                dbConnection.rollback()
                dbConnection.close()
            except Exception:
                pass
            return (False, 0, f'{type(e).__name__}: {e}')

    def _buildClassRows(self, className, instances, tableColumns,
                        treePathIndex=None):
        """Serialize one class's instances into (allCols, rows).

        Pure Python — no database work at all — so the whole-tree
        persist can do ALL of this BEFORE it opens its write
        transaction. That is what keeps the transaction (and therefore
        the window in which a reader is blocked) at a fraction of a
        second.

        `treePathIndex` (§51 addendum 3) is the manager's one-DFS index
        of the object tree. Without it every row pays a FULL depth-first
        search of the whole tree for its `_branch_path` — 42 297 210
        recursive calls for 10 870 rows, measured, 99.7 % of a 40-100 s
        flush. With it the same answer is a dict lookup. The value
        written is byte-identical either way."""
        serializableTypes = (str, int, float, bool, bytes, type(None))
        scope = self.instanceScope
        writeCols = [c for c in tableColumns
                     if c not in ('_branch_path', '_instance_id')]
        useScope = bool(scope) and '_instance_id' in tableColumns
        useBranch = '_branch_path' in tableColumns
        allCols = list(writeCols)
        if useScope:
            allCols.append('_instance_id')
        if useBranch:
            allCols.append('_branch_path')
        typing = None
        if self.manager is not None:
            typing = getattr(self.manager, 'objectTypingDict',
                             {}).get(className)
        rows = []
        for instance in instances:
            info = instance.__dict__
            values = []
            for colName in writeCols:
                value = info.get(colName)
                try:
                    if isinstance(value, list) and not value:
                        value = None
                    elif isinstance(value, (list, dict)):
                        value = json.dumps(value, default=str)
                    elif not isinstance(value, serializableTypes):
                        value = str(value)
                except Exception:
                    value = str(value)
                values.append(value)
            if useScope:
                values.append(scope)
            if useBranch:
                treePath = None
                try:
                    if typing is not None:
                        if treePathIndex is None:
                            treePath = typing.serializeTreePath(instance)
                        else:
                            treePath = typing.serializeTreePath(
                                instance, treePathIndex=treePathIndex)
                except TypeError:
                    # a typing double from before §51 addendum 3 — ask
                    # it the old way rather than losing the path
                    try:
                        treePath = typing.serializeTreePath(instance)
                    except Exception:
                        treePath = None
                except Exception:
                    treePath = None
                values.append(treePath)
            rows.append(tuple(values))
        return (allCols, rows)

    def _writeClassBatch(self, dbCursor, className, allCols, rows):
        """The DELETE (scoped) + executemany REPLACE pair. Raises on
        failure; commits nothing — the caller owns the transaction.
        A class tracked by the isle ledger writes its change record on
        the same cursor, so it commits or rolls back with the rows."""
        scope = self.instanceScope
        ledger = self._trackedBy(className)
        if ledger is not None:
            allCols, rows = ledger.track_class(dbCursor, self.adapter,
                                               className, allCols, rows,
                                               scope)
        if scope:
            dbCursor.execute(
                f'DELETE FROM {className} WHERE _instance_id = '
                f'{self.adapter.placeholder}', (scope,))
        else:
            dbCursor.execute(f'DELETE FROM {className}')
        if rows:
            dbCursor.executemany(
                self.adapter.replaceSQL(className, allCols), rows)

    # ------------------------------------------------------------------
    # §51 addendum 2 — ATOMIC whole-tree persist.
    #
    # persistTree is DELETE+REPLACE per class. With a commit per class
    # the file spent the whole flush (~60 s on the home instance) in a
    # state that was partly new and partly old, and — worse — a class
    # that fell back to the row-by-row path was visibly EMPTY between
    # its DELETE and its last INSERT. A container booting inside that
    # window read the short state (`[DB] Restoring 2 instances of
    # AppPermissionProfile` when three existed) and its own boot flush
    # wrote the short state back. Rows died that way.
    #
    # The fix has three parts:
    #   1. serialize every row OUTSIDE any transaction (_buildClassRows),
    #   2. write the whole tree inside ONE transaction, so a reader sees
    #      the old tree or the new tree and never a mixture,
    #   3. publish a `polari_persist_state` marker, COMMITTED BEFORE the
    #      transaction opens and cleared after it closes, so ANOTHER
    #      process can tell a flush is in flight and decline to write
    #      its own (older, possibly partial) reading back.
    # ------------------------------------------------------------------

    PERSIST_STATE_TABLE = 'polari_persist_state'

    def ensurePersistStateTable(self):
        """Create the marker table if absent. Never raises."""
        try:
            conn = self.adapter.connect()
            conn.cursor().execute(
                f'CREATE TABLE IF NOT EXISTS {self.PERSIST_STATE_TABLE} ('
                'scope TEXT PRIMARY KEY, pid INTEGER, host TEXT, '
                'started_at REAL, finished_at REAL, '
                'classes INTEGER, rows INTEGER)')
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f'[DB] persist-state table unavailable ({e}) — the '
                  f'flush still runs, without cross-process guarding',
                  flush=True)
            return False

    def _persistStateScope(self):
        return self.instanceScope or '(default)'

    def readPersistState(self):
        """The marker row, or None. Never raises."""
        try:
            conn = self.adapter.connect()
            cur = conn.cursor()
            cur.execute(
                f'SELECT pid, host, started_at, finished_at, classes, '
                f'rows FROM {self.PERSIST_STATE_TABLE} WHERE scope = '
                f'{self.adapter.placeholder}', (self._persistStateScope(),))
            row = cur.fetchone()
            conn.close()
        except Exception:
            return None
        if not row:
            return None
        return {'pid': row[0], 'host': row[1], 'started_at': row[2],
                'finished_at': row[3], 'classes': row[4], 'rows': row[5]}

    def persistInProgress(self, staleSeconds=600):
        """Another live process's UNFINISHED persist, or None.

        Our own pid never blocks us, and a marker older than
        `staleSeconds` is treated as abandoned (a process killed
        mid-flush must not wedge every later flush forever)."""
        state = self.readPersistState()
        if not state or state.get('finished_at'):
            return None
        if state.get('pid') == os.getpid():
            return None
        started = state.get('started_at') or 0
        if (time.time() - started) > staleSeconds:
            return None
        return state

    def markPersistStarted(self):
        """Publish "a flush is in flight" — its own committed
        transaction, so other processes can actually see it."""
        try:
            import socket
            conn = self.adapter.connect()
            conn.cursor().execute(
                self.adapter.replaceSQL(
                    self.PERSIST_STATE_TABLE,
                    ['scope', 'pid', 'host', 'started_at',
                     'finished_at', 'classes', 'rows']),
                (self._persistStateScope(), os.getpid(),
                 socket.gethostname(), time.time(), None, 0, 0))
            conn.commit()
            conn.close()
            return True
        except Exception:
            return False

    def markPersistFinished(self, classes=0, rows=0):
        """Clear the in-flight marker and record what landed."""
        try:
            import socket
            conn = self.adapter.connect()
            cur = conn.cursor()
            cur.execute(
                f'SELECT started_at FROM {self.PERSIST_STATE_TABLE} '
                f'WHERE scope = {self.adapter.placeholder}',
                (self._persistStateScope(),))
            row = cur.fetchone()
            started = row[0] if row else time.time()
            cur.execute(
                self.adapter.replaceSQL(
                    self.PERSIST_STATE_TABLE,
                    ['scope', 'pid', 'host', 'started_at',
                     'finished_at', 'classes', 'rows']),
                (self._persistStateScope(), os.getpid(),
                 socket.gethostname(), started, time.time(),
                 classes, rows))
            conn.commit()
            conn.close()
            return True
        except Exception:
            return False

    def prepareClassBatch(self, className, instances, treePathIndex=None):
        """Serialize one class ready for the tree transaction.

        Returns (ok, (allCols, rows), error). Does no writing, holds no
        transaction — safe to call for every class up front."""
        if className not in self.tables:
            return (False, None, 'no table')
        try:
            conn = self.adapter.connect()
            ledger = self._trackedBy(className)
            if ledger is not None:
                # schema first, outside the tree transaction (a DDL statement commits on MariaDB)
                ledger.ensure(conn, self.adapter, className)
            tableColumns = self.adapter.tableColumns(conn, className)
            conn.close()
        except Exception as e:
            return (False, None, f'{type(e).__name__}: {e}')
        try:
            allCols, rows = self._buildClassRows(
                className, instances, tableColumns,
                treePathIndex=treePathIndex)
        except Exception as e:
            return (False, None, f'{type(e).__name__}: {e}')
        return (True, (allCols, rows), '')

    def writePreparedBatches(self, prepared):
        """Write every prepared class in ONE transaction.

        `prepared` is an ordered list of (className, allCols, rows).
        Each class gets a SAVEPOINT, so one bad class rolls back to
        exactly its own rows (leaving that class's OLD rows in place
        for the row-by-row fallback to replace) without losing the
        rest of the tree.

        Returns (ok, written, failed, rowsWritten):
          ok           False = the transaction itself never landed;
                       the caller must fall back to the legacy
                       per-class path for EVERYTHING.
          written      [className, ...] that committed
          failed       {className: error} to retry row-by-row
          rowsWritten  rows in `written`
        """
        written, failed, rowsWritten = [], {}, 0
        try:
            conn = self.adapter.connect()
            try:
                conn.isolation_level = None   # sqlite: we drive BEGIN
            except Exception:
                pass
            cur = conn.cursor()
            cur.execute(self.adapter.beginTransactionSQL)
        except Exception as e:
            try:
                conn.close()
            except Exception:
                pass
            return (False, [], {'*': f'{type(e).__name__}: {e}'}, 0)
        for className, allCols, rows in prepared:
            savepoint = 'polari_cls'
            try:
                cur.execute(f'SAVEPOINT {savepoint}')
                self._writeClassBatch(cur, className, allCols, rows)
                cur.execute(f'RELEASE {savepoint}')
                written.append(className)
                rowsWritten += len(rows)
            except Exception as e:
                failed[className] = f'{type(e).__name__}: {e}'
                try:
                    cur.execute(f'ROLLBACK TO {savepoint}')
                    cur.execute(f'RELEASE {savepoint}')
                except Exception:
                    pass
        try:
            cur.execute('COMMIT')
            conn.close()
        except Exception as e:
            try:
                conn.rollback()
                conn.close()
            except Exception:
                pass
            return (False, [], {'*': f'commit failed: '
                                     f'{type(e).__name__}: {e}'}, 0)
        for className in written:
            try:
                self.cache.invalidateTable(
                    self.name, self._scopedCacheTable(className))
            except Exception:
                pass
            self._recordCleanSave(className)
        return (True, written, failed, rowsWritten)

    def _recordCleanSave(self, className):
        """Failure-isolated stabilization hook."""
        try:
            from polariDataTyping.schema_stability import record_clean_save
            record_clean_save(self.manager, className)
        except Exception:
            pass

    def _handleSaveMismatch(self, className, rowList, valueList, error):
        """The smooth OOPS handler around schema_stability. Returns
        True when the adapted retry landed the write."""
        if className in ('SchemaStabilityProfile',
                         'SchemaDeviationEvent'):
            # never record events ABOUT the event/profile classes —
            # a failing meta-save must not cascade into more saves
            print(f'[DB-Save] meta-class {className} save failed; '
                  'not tracked (no cascade)', flush=True)
            return False
        try:
            from polariDataTyping.schema_stability import (
                handle_save_mismatch,
            )
        except Exception:
            return False

        def adapt_column(colName):
            sql = self.adapter.modifyColumnSQL(className, colName, 'TEXT')
            if not sql:
                return False  # dialect can't widen in place — coerce
            conn = self.adapter.connect()
            try:
                conn.cursor().execute(sql)
                conn.commit()
                print(f'[DB-Save] widened {className}.{colName} -> TEXT',
                      flush=True)
                return True
            finally:
                conn.close()

        def retry(columns, values):
            conn = self.adapter.connect()
            try:
                conn.cursor().execute(
                    self.adapter.replaceSQL(className, columns),
                    tuple(values))
                conn.commit()
                self.cache.invalidateTable(
                    self.name, self._scopedCacheTable(className))
                return True
            finally:
                conn.close()

        try:
            report = handle_save_mismatch(
                self.manager, className, rowList, valueList,
                db_error=error, adapt_column=adapt_column, retry=retry)
            print(f'[DB-Save] schema-stability outcome for {className}: '
                  f'{report.get("action")}', flush=True)
            return bool(report.get('saved'))
        except Exception as e2:
            print(f'[DB-Save] schema-stability handler failed: {e2}',
                  flush=True)
            return False

    #Returns a List of Two Lists, the first of which contains the class variables, and the
    #second of which is the list of all instances as tuples of the requested class, which have
    #the same order as and are the corresponding values of the first list.
    def getAllInTable(self, tableName):
        cacheTable = self._scopedCacheTable(tableName)
        cached = self.cache.getTable(self.name, cacheTable)
        if cached is not None:
            return cached
        scope = self.instanceScope
        commandString = 'SELECT * FROM ' + tableName + ';'
        params = ()
        if scope:
            commandString = ('SELECT * FROM ' + tableName
                             + ' WHERE _instance_id = '
                             + self.adapter.placeholder + ';')
            params = (scope,)
        dbConnection = self.adapter.connect()
        dbCursor = dbConnection.cursor()
        print(commandString)
        try:
            dbCursor.execute(commandString, params)
        except Exception:
            if not scope:
                raise
            # legacy table without _instance_id — honest unscoped read
            dbCursor.execute('SELECT * FROM ' + tableName + ';')
        dataSets = dbCursor.fetchall()
        columns = dbCursor.description
        columnNames = []
        for column in columns:
            columnNames.append(column[0])
        tempList = [columnNames, dataSets]
        dataSets = tuple(tempList)
        dbConnection.close()
        self.cache.setTable(self.name, cacheTable, columnNames, dataSets[1])
        return dataSets

    def getAllInTableForInstance(self, tableName, instanceScope):
        """xsim-3 shared-DB peer rung: read ANOTHER instance's rows from
        the shared object DB (same MariaDB, different _instance_id) —
        the cheap cross-instance read, no network hop. READ-ONLY seam:
        writes to peer rows go through the lease path (xsim-4), never
        through here. Uncached (peer data must not stale-mask under the
        local instance's cache keys); refuses honestly when the shared
        DB is off."""
        if not self.instanceScope:
            return {'ok': False,
                    'error': 'shared object DB is off '
                             '(POLARI_SHARED_OBJECT_DB) — no peer rows '
                             'live in this database'}
        commandString = ('SELECT * FROM ' + tableName
                         + ' WHERE _instance_id = '
                         + self.adapter.placeholder + ';')
        dbConnection = self.adapter.connect()
        try:
            dbCursor = dbConnection.cursor()
            dbCursor.execute(commandString, (str(instanceScope),))
            rows = dbCursor.fetchall()
            columnNames = [column[0] for column in dbCursor.description]
        except Exception as e:
            return {'ok': False,
                    'error': f"peer read of '{tableName}' for instance "
                             f"'{instanceScope}' failed: {e}"}
        finally:
            dbConnection.close()
        return {'ok': True, 'columns': columnNames, 'rows': rows}

    def getAllInTableAllScopes(self, tableName):
        """xsim-4 shared lock table: read a table ACROSS every
        instance scope (unscoped SELECT) — used by the object-lock
        enforcement sweep so instance b refuses writes to rows locked
        by instance a's run. Read-only; refuses when sharing is off."""
        if not self.instanceScope:
            return {'ok': False,
                    'error': 'shared object DB is off '
                             '(POLARI_SHARED_OBJECT_DB)'}
        dbConnection = self.adapter.connect()
        try:
            dbCursor = dbConnection.cursor()
            dbCursor.execute('SELECT * FROM ' + tableName + ';')
            rows = dbCursor.fetchall()
            columnNames = [column[0] for column in dbCursor.description]
        except Exception as e:
            return {'ok': False,
                    'error': f"cross-scope read of '{tableName}' "
                             f'failed: {e}'}
        finally:
            dbConnection.close()
        return {'ok': True, 'columns': columnNames, 'rows': rows}

    def updateRowForInstance(self, tableName, rowId, fields,
                             instanceScope):
        """xsim-4 automated remote write: parameterized UPDATE of ONE
        row owned by another instance (`_instance_id = instanceScope`).
        Callers MUST have validated the fencing token first — this is
        the mechanical seam, not the policy seam. Field names are
        identifier-checked (never interpolated raw)."""
        if not self.instanceScope:
            return {'ok': False,
                    'error': 'shared object DB is off '
                             '(POLARI_SHARED_OBJECT_DB)'}
        clean = {k: v for k, v in (fields or {}).items()
                 if isinstance(k, str) and k.isidentifier()
                 and not k.startswith('_')}
        if not clean:
            return {'ok': False,
                    'error': 'no writable fields (identifiers only, '
                             'never _-prefixed infrastructure columns)'}
        ph = self.adapter.placeholder
        setClause = ', '.join(f'{self.adapter.quoteIdent(k)} = {ph}' for k in clean)
        commandString = (f'UPDATE {tableName} SET {setClause} '
                         f'WHERE id = {ph} AND _instance_id = {ph};')
        dbConnection = self.adapter.connect()
        try:
            dbCursor = dbConnection.cursor()
            dbCursor.execute(commandString,
                             tuple(clean.values())
                             + (str(rowId), str(instanceScope)))
            affected = dbCursor.rowcount
            dbConnection.commit()
        except Exception as e:
            return {'ok': False,
                    'error': f"remote write to '{tableName}' id "
                             f"'{rowId}' @ '{instanceScope}' "
                             f'failed: {e}'}
        finally:
            dbConnection.close()
        if affected == 0:
            return {'ok': False,
                    'error': f"no {tableName} row id '{rowId}' owned "
                             f"by instance '{instanceScope}' — "
                             'nothing written'}
        return {'ok': True, 'rowsAffected': affected,
                'fieldsChanged': sorted(clean)}

    #Uses a Directory Path and file name together with a class name to import a specific class
    #The Directory Path must exist either at the same location the class is defined or at 
    #Then creates a table by grabbing data from that Class, with all data types set to Text.
    def makeTableByClass(self, absDirPath, definingFile, className):
        #compares the absolute paths of this file and the directory where the class is defined
        #the first character at which the two paths diverge is stored into divIndex
        if(absDirPath != None and definingFile != None and className != None):
            classInstantiationMethod = getAccessToClass(absDirPath, definingFile, className, returnMethod=True)
            defaultClassInstance = classInstantiationMethod()
            classInfoDict = defaultClassInstance.__dict__
            classElementRows = []
            classTypingObj = None
            for objTyping in (self.manager).objectTyping:
                if(objTyping.className == className):
                    classTypingObj = objTyping
                    break
            # If polyTypedVars analysis has been populated, use smart schema generation
            if classTypingObj is not None and classTypingObj.polyTypedVarsDict:
                classTypingObj.makeTypedTableFromAnalysis()
                return
            #The case where no typing information has been entered for the object related to tables
            if(classTypingObj.identifiers == [] and classTypingObj.polyTypedVars == []):
                for classElement in classInfoDict:
                    if(not callable(classElement)):
                        #Allocates all variables to a generalized text type if they are not defined
                        if(classElement == 'name' or classElement == 'identifier'):
                            classElementRows.append((classElement + ' text' + ' PRIMARY KEY'))
                        elif((self.tables).__contains__(classElement)):
                            classElementRows.append((classElement + ' text' + ' FOREIGN KEY'))
                        else:
                            classElementRows.append((classElement + ' text'))
            elif(classTypingObj.identifiers != []):
                for classElement in classInfoDict:
                    if(not callable(classElement)):
                        #Allocates all variables to a generalized text type if they are not defined
                        if((self.tables).__contains__(classElement)):
                            classElementRows.append((classElement + ' text' + ' FOREIGN KEY'))
                        else:
                            classElementRows.append((classElement + ' text'))
            self.makeSQLiteTable(tableName=className, rowList=classElementRows)
        else:
            print("Make sure to enter all three parameters into the makeTableByClass function!  Enter the"
            +"absolute directory path to the folder of the class to be made into a Database table first, then"
            + "enter the name of the file (without extension) where the class is defined second, then enter"
            +"the class name third.")

    def _scopeColumnDefs(self, rowList):
        """Shared-DB transform of sqlite-affinity column defs: add the
        `_instance_id` discriminator and fold every primary key into a
        composite (pk..., _instance_id) so two instances can hold the
        same id without clobbering each other. No scope → unchanged."""
        if not self.instanceScope:
            return list(rowList)
        import re as _re
        out, pk_cols = [], []
        for row in rowList:
            stripped = row.strip()
            table_pk = _re.match(r'(?i)^PRIMARY KEY\s*\(([^)]*)\)',
                                 stripped)
            if table_pk:
                pk_cols += [c.strip() for c in
                            table_pk.group(1).split(',')]
                continue  # re-emitted as the composite below
            if _re.search(r'(?i)\bPRIMARY KEY\b', stripped):
                pk_cols.append(stripped.split()[0])
                stripped = _re.sub(r'(?i)\s*PRIMARY KEY', '', stripped)
            out.append(stripped)
        out.append('_instance_id TEXT')
        if pk_cols:
            out.append('PRIMARY KEY ('
                       + ', '.join(pk_cols + ['_instance_id']) + ')')
        return out

    #Takes in a table name and a list of strings, with each string having (Keyword, data type,
    #special conditions)
    def makeSQLiteTable(self, tableName, rowList):
        # Name kept for its many call sites — the adapter translates the
        # sqlite-affinity column defs into whichever dialect is active.
        if self.isRemote:
            print(f'[DB] makeSQLiteTable: skipping {tableName} (isRemote={self.isRemote})', flush=True)
            return
        if not self.adapter.databaseExists() and self.adapter.dialect == 'sqlite':
            print(f'[DB] makeSQLiteTable: database not found, cannot create table {tableName}', flush=True)
            return
        translatedRows = self.adapter.translateColumnDefs(
            self._scopeColumnDefs(rowList))
        commandString = ('CREATE TABLE IF NOT EXISTS ' + tableName + ' ('
                         + ', '.join(translatedRows) + ');')
        dbConnection = self.adapter.connect()
        dbCursor = dbConnection.cursor()
        try:
            dbCursor.execute(commandString)
            dbConnection.commit()
            if tableName not in self.tables:
                self.tables.append(tableName)
            self._syncTableColumns(dbConnection, tableName, translatedRows)
            dbConnection.commit()
            # the SQL keyword guard: note every keyword column it protected, and check the names come back out of SQL the same
            from polariDBmanagement import sql_keyword_guard as KG
            declared = KG.columns_of(rowList)
            for col in declared:
                KG.note(col, tableName, self.adapter.dialect)
            if any(KG.is_keyword(c, self.adapter.dialect) for c in declared):
                KG.check_roundtrip(tableName, declared, self.adapter.tableColumns(dbConnection, tableName), self.adapter.dialect)
        except Exception as e:
            print(f'[DB] CREATE TABLE failed for {tableName}: {e}', flush=True)
            print(f'[DB] SQL: {commandString}', flush=True)
        dbConnection.close()

    def _syncTableColumns(self, dbConnection, tableName, rowList):
        """Add columns the class declares but an existing table lacks.

        CREATE TABLE IF NOT EXISTS never alters an existing table, so a
        class that gains a field after a volume was created would have
        that field silently dropped by saveInstanceInDB (which only
        writes columns present in the schema). Mirrors the ALTER TABLE
        path createClassAPI already uses for dynamic classes. Old rows
        read back NULL for the new column and fall back to the field
        default on load.
        """
        existingColumns = set(
            self.adapter.tableColumns(dbConnection, tableName))
        dbCursor = dbConnection.cursor()
        for row in rowList:
            parts = row.split()
            if len(parts) < 2:
                continue
            # rowList may be dialect-translated — names can arrive
            # quoted (`x` / "x"); compare and re-quote canonically.
            colName, colType = parts[0].strip('`"'), parts[1]
            if colName in existingColumns or colName.upper() == 'PRIMARY':
                continue
            # A KEY-constrained column can't gain its constraint via ADD
            # COLUMN; it is added as a plain column so values are kept.
            try:
                dbCursor.execute(
                    self.adapter.addColumnSQL(tableName, colName, colType))
                print(f'[DB] Schema sync: added column {tableName}.{colName} '
                      f'({colType})', flush=True)
            except Exception as e:
                print(f'[DB] Schema sync: could not add {tableName}.{colName}:'
                      f' {e}', flush=True)

    def deleteRowsWhere(self, tableName, column, value):
        """Delete rows where `column` equals `value`. Returns the number of
        rows removed, or -1 when the table/DB is unavailable."""
        # Internal tables (e.g. _dynamic_class_registry) are created
        # directly and never enter self.tables — don't gate those.
        if tableName not in self.tables and not tableName.startswith('_'):
            return -1
        try:
            scope = self.instanceScope
            dbConnection = self.adapter.connect()
            cursor = dbConnection.cursor()
            sql = (f'DELETE FROM {tableName} WHERE {self.adapter.quoteIdent(column)} = '
                   f'{self.adapter.placeholder}')
            params = (value,)
            if scope:
                sql += f' AND _instance_id = {self.adapter.placeholder}'
                params = (value, scope)
            cursor.execute(sql, params)
            dbConnection.commit()
            deleted = cursor.rowcount
            dbConnection.close()
            self.cache.invalidateTable(
                self.name, self._scopedCacheTable(tableName))
            print(f'[DB] Deleted {deleted} row(s) from {tableName} '
                  f'where {column}={value!r}', flush=True)
            return deleted
        except Exception as e:
            print(f'[DB] deleteRowsWhere failed for {tableName}: {e}', flush=True)
            return -1

    def deleteAllFromTable(self, tableName):
        """Delete all rows from a table (this instance's rows only,
        in shared-DB mode — other instances' rows are not ours to
        delete)."""
        try:
            scope = self.instanceScope
            dbConnection = self.adapter.connect()
            if scope:
                dbConnection.cursor().execute(
                    f'DELETE FROM {tableName} WHERE _instance_id = '
                    f'{self.adapter.placeholder}', (scope,))
            else:
                dbConnection.cursor().execute(f'DELETE FROM {tableName}')
            dbConnection.commit()
            dbConnection.close()
            self.cache.invalidateTable(
                self.name, self._scopedCacheTable(tableName))
            print(f'[DB] Deleted all rows from {tableName}'
                  + (f' (instance {scope})' if scope else ''),
                  flush=True)
        except Exception as e:
            print(f'[DB] Error deleting rows from {tableName}: {e}', flush=True)

    def dropTable(self, tableName):
        """Drop a table from the database and remove it from self.tables."""
        if self.instanceScope:
            # a shared table holds OTHER instances' rows — dropping it
            # is not this instance's call; clear our rows instead.
            print(f'[DB] REFUSED drop of shared table {tableName} '
                  f'(shared-DB mode) — deleting instance '
                  f'"{self.instanceScope}" rows instead', flush=True)
            self.deleteAllFromTable(tableName)
            return
        try:
            dbConnection = self.adapter.connect()
            dbConnection.cursor().execute(f'DROP TABLE IF EXISTS {tableName}')
            dbConnection.commit()
            dbConnection.close()
            if tableName in self.tables:
                self.tables.remove(tableName)
            self.cache.invalidateTable(self.name, tableName)
            print(f'[DB] Dropped table {tableName}', flush=True)
        except Exception as e:
            print(f'[DB] Error dropping table {tableName}: {e}', flush=True)

    #Loads the metadata about the database into python by connecting to the already existing database
    def loadDB_byFile(self, filePath):
        if(self.adapter.databaseExists()):
            dbConnection = self.adapter.connect()
            self.tables = list(self.adapter.listTables(dbConnection))
            dbConnection.close()
        else:
            print(f"Error: Database not found ({self.adapter.dialect}: {self.name})")

    #Recieves metadata about the database 
    def loadDB_byJSON(self, jsonString):
        if(jsonString[0]['class'] == 'managedDataBase'):
            self.name = jsonString[0]['data']['name']
            self.DBfile = jsonString[0]['data']['DBfile']
            self.DBtype = jsonString[0]['data']['DBtype']
            self.tables = jsonString[0]['data']['tables']
        else:
            print("Error: Passed string was not a valid database defining json string, stop fucking up json.")

    def loadDB_byDB(self, dbPath):
        if(os.path.exists(dbPath)):
            dbConnection = sqlite3.connect(dbPath)
            dbCursor = dbConnection.cursor()
            dbCursor.execute("SELECT name, DBfile, DBtype, tables"
            + "FROM managedDataBase WHERE name=" + self.name)
            self.tables = dbCursor.fetchall()
            dbConnection.commit()
            dbConnection.close()
        else:
            print("Error: Database file not found at location " + dbPath + " cannot load database, dumbass.")