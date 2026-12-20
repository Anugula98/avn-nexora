//go:build !windows

package agent

import "errors"

type unsupported struct{}

// NewSystemPrinter returns a printer that refuses: raw spooler printing exists only on Windows.
// Use -dry-run-dir to test on other systems.
func NewSystemPrinter() Printer { return unsupported{} }

func (unsupported) Check(string) error {
	return errors.New("raw printing is supported on Windows only; use -dry-run-dir to test")
}

func (unsupported) Print(string, []byte) error {
	return errors.New("raw printing is supported on Windows only; use -dry-run-dir to test")
}
