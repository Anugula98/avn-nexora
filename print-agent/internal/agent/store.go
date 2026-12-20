package agent

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sync"
	"time"
)

// Report is a result the server has not yet acknowledged. It is kept on disk and re-sent.
type Report struct {
	TaskID  int64  `json:"task_id"`
	Outcome string `json:"outcome"` // "printed" or "failed"
	Error   string `json:"error,omitempty"`
}

type stateFile struct {
	Seen     map[string]int64 `json:"seen"`     // task id -> unix time to forget it
	Printing map[string]int64 `json:"printing"` // task id -> unix time printing began
	Pending  []Report         `json:"pending"`
}

// Store remembers, across restarts, which orders were handled. It is what stops a crash or a
// restart from printing an order twice (threat model, control 9): an order is written as seen
// and as "printing" *before* any byte goes to the printer.
type Store struct {
	mu   sync.Mutex
	path string
	st   stateFile
	now  func() time.Time
}

const keepSeen = 7 * 24 * time.Hour

// OpenStore loads (or creates) the state file.
func OpenStore(path string, now func() time.Time) (*Store, error) {
	s := &Store{path: path, now: now, st: stateFile{
		Seen: map[string]int64{}, Printing: map[string]int64{},
	}}
	raw, err := os.ReadFile(path)
	switch {
	case errors.Is(err, os.ErrNotExist):
	case err != nil:
		return nil, err
	default:
		if err := json.Unmarshal(raw, &s.st); err != nil {
			// Never guess: a damaged state file could allow a repeat print.
			return nil, fmt.Errorf("state file %s is damaged (%v): fix or remove it on purpose", path, err)
		}
		if s.st.Seen == nil {
			s.st.Seen = map[string]int64{}
		}
		if s.st.Printing == nil {
			s.st.Printing = map[string]int64{}
		}
	}
	return s, nil
}

func (s *Store) save() error {
	raw, err := json.Marshal(s.st)
	if err != nil {
		return err
	}
	tmp := s.path + ".tmp"
	if err := os.MkdirAll(filepath.Dir(s.path), 0o700); err != nil {
		return err
	}
	if err := os.WriteFile(tmp, raw, 0o600); err != nil {
		return err
	}
	return os.Rename(tmp, s.path)
}

// HasSeen reports whether this order id was already taken.
func (s *Store) HasSeen(id int64) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	_, ok := s.st.Seen[fmt.Sprint(id)]
	return ok
}

// Begin records that the order is being printed. It fails if it was seen before, so two
// goroutines or two runs cannot both start it.
func (s *Store) Begin(id int64) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	key := fmt.Sprint(id)
	if _, ok := s.st.Seen[key]; ok {
		return errors.New("order already handled")
	}
	now := s.now()
	s.st.Seen[key] = now.Add(keepSeen).Unix()
	s.st.Printing[key] = now.Unix()
	for k, until := range s.st.Seen { // forget old ids
		if until < now.Unix() {
			delete(s.st.Seen, k)
		}
	}
	return s.save()
}

// MarkSeen records a refused order so it is not examined again.
func (s *Store) MarkSeen(id int64) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.st.Seen[fmt.Sprint(id)] = s.now().Add(keepSeen).Unix()
	return s.save()
}

// Finish ends a print and queues the report for the server.
func (s *Store) Finish(id int64, outcome, errText string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	delete(s.st.Printing, fmt.Sprint(id))
	return s.addPending(Report{TaskID: id, Outcome: outcome, Error: errText})
}

// AddReport queues a report for an order that never reached the printer (a refusal).
func (s *Store) AddReport(r Report) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.addPending(r)
}

func (s *Store) addPending(r Report) error {
	for _, p := range s.st.Pending {
		if p.TaskID == r.TaskID {
			return s.save()
		}
	}
	s.st.Pending = append(s.st.Pending, r)
	return s.save()
}

// Pending returns the reports still to send.
func (s *Store) Pending() []Report {
	s.mu.Lock()
	defer s.mu.Unlock()
	return append([]Report(nil), s.st.Pending...)
}

// Acknowledged removes a report the server has accepted (or can never accept).
func (s *Store) Acknowledged(id int64) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	kept := s.st.Pending[:0]
	for _, p := range s.st.Pending {
		if p.TaskID != id {
			kept = append(kept, p)
		}
	}
	s.st.Pending = kept
	return s.save()
}

// RecoverInterrupted turns every order that was mid-print when the agent stopped into a failed
// report. It is never printed again: the label may or may not have come out, and a person must
// decide (the server shows it as failed and staff queue a new order with a reason).
func (s *Store) RecoverInterrupted() ([]int64, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	var ids []int64
	for key := range s.st.Printing {
		var id int64
		if _, err := fmt.Sscan(key, &id); err != nil {
			continue
		}
		ids = append(ids, id)
		delete(s.st.Printing, key)
		_ = s.addPendingLocked(Report{
			TaskID: id, Outcome: "failed",
			Error: "Agent stopped while printing; not retried. Check the printer.",
		})
	}
	return ids, s.save()
}

func (s *Store) addPendingLocked(r Report) error {
	for _, p := range s.st.Pending {
		if p.TaskID == r.TaskID {
			return nil
		}
	}
	s.st.Pending = append(s.st.Pending, r)
	return nil
}
