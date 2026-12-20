//go:build !windows

package agent

import "errors"

// On a non-Windows machine there is no DPAPI. Keeping the key unprotected is allowed only when
// asked for on purpose (tests and development). The file is still readable by its owner only.

// DefaultProtection is the key protection to use when enrolling on this OS.
func DefaultProtection(allowUnprotected bool) (string, error) {
	if !allowUnprotected {
		return "", errors.New("this system has no key protection; run on Windows, or pass -allow-unprotected-key for testing only")
	}
	return "none", nil
}

// Protect returns data unchanged (mode "none" only).
func Protect(mode string, data []byte) ([]byte, error) {
	if mode != "none" {
		return nil, errors.New("this key needs Windows DPAPI")
	}
	return data, nil
}

// Unprotect returns data unchanged (mode "none" only).
func Unprotect(mode string, data []byte) ([]byte, error) {
	if mode != "none" {
		return nil, errors.New("this key needs Windows DPAPI")
	}
	return data, nil
}
