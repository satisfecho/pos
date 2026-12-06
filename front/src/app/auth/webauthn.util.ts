/**
 * Browser WebAuthn helpers (no third-party SDK) for passkey create/get (#517).
 */

/** Soft prompt after password login with no passkeys (#537 Flow B); staff shell reads this. */
export const PASSKEY_SETUP_OFFER_KEY = 'pos_passkey_setup_offer';
export const PASSKEY_SETUP_SKIP_KEY = 'pos_passkey_setup_skipped';

function bufferToBase64url(buffer: ArrayBuffer | ArrayBufferView): string {
  const bytes =
    buffer instanceof ArrayBuffer
      ? new Uint8Array(buffer)
      : new Uint8Array(buffer.buffer, buffer.byteOffset, buffer.byteLength);
  let binary = '';
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]!);
  }
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

function base64urlToBuffer(value: string): ArrayBuffer {
  const padded = value.replace(/-/g, '+').replace(/_/g, '/');
  const pad = padded.length % 4 === 0 ? '' : '='.repeat(4 - (padded.length % 4));
  const binary = atob(padded + pad);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

function mapCredDesc(desc: { id: string; type?: string; transports?: string[] }): PublicKeyCredentialDescriptor {
  return {
    type: (desc.type as PublicKeyCredentialType) || 'public-key',
    id: base64urlToBuffer(desc.id),
    transports: desc.transports as AuthenticatorTransport[] | undefined,
  };
}

/** PublicKeyCredentialCreationOptions from JSON (base64url challenge/user/exclude). */
export function creationOptionsFromJson(publicKey: Record<string, unknown>): PublicKeyCredentialCreationOptions {
  const user = publicKey['user'] as { id: string; name: string; displayName: string };
  const exclude = (publicKey['excludeCredentials'] as { id: string; type?: string; transports?: string[] }[]) || [];
  const base = publicKey as unknown as PublicKeyCredentialCreationOptions;
  return {
    ...base,
    challenge: base64urlToBuffer(String(publicKey['challenge'])),
    user: {
      id: base64urlToBuffer(user.id),
      name: user.name,
      displayName: user.displayName,
    },
    excludeCredentials: exclude.map(mapCredDesc),
  };
}

/** PublicKeyCredentialRequestOptions from JSON. */
export function requestOptionsFromJson(publicKey: Record<string, unknown>): PublicKeyCredentialRequestOptions {
  const allow = (publicKey['allowCredentials'] as { id: string; type?: string; transports?: string[] }[]) || [];
  const base = publicKey as unknown as PublicKeyCredentialRequestOptions;
  return {
    ...base,
    challenge: base64urlToBuffer(String(publicKey['challenge'])),
    allowCredentials: allow.length ? allow.map(mapCredDesc) : undefined,
  };
}

/** Serialize PublicKeyCredential for the API (JSON-friendly base64url). */
export function credentialToJson(cred: PublicKeyCredential): Record<string, unknown> {
  const response = cred.response;
  const out: Record<string, unknown> = {
    id: cred.id,
    rawId: bufferToBase64url(cred.rawId),
    type: cred.type,
    clientExtensionResults: cred.getClientExtensionResults?.() ?? {},
  };
  if (response instanceof AuthenticatorAttestationResponse) {
    const transports =
      typeof (response as AuthenticatorAttestationResponse & { getTransports?: () => string[] }).getTransports ===
      'function'
        ? (response as AuthenticatorAttestationResponse & { getTransports: () => string[] }).getTransports()
        : undefined;
    out['response'] = {
      clientDataJSON: bufferToBase64url(response.clientDataJSON),
      attestationObject: bufferToBase64url(response.attestationObject),
      transports,
    };
  } else if (response instanceof AuthenticatorAssertionResponse) {
    out['response'] = {
      clientDataJSON: bufferToBase64url(response.clientDataJSON),
      authenticatorData: bufferToBase64url(response.authenticatorData),
      signature: bufferToBase64url(response.signature),
      userHandle: response.userHandle ? bufferToBase64url(response.userHandle) : null,
    };
  }
  return out;
}

export function webauthnSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.PublicKeyCredential !== 'undefined' &&
    typeof navigator.credentials?.create === 'function' &&
    typeof navigator.credentials?.get === 'function'
  );
}

export async function createPasskey(publicKey: Record<string, unknown>): Promise<Record<string, unknown>> {
  const options = creationOptionsFromJson(publicKey);
  const cred = (await navigator.credentials.create({ publicKey: options })) as PublicKeyCredential | null;
  if (!cred) {
    throw new Error('webauthn_cancelled');
  }
  return credentialToJson(cred);
}

export async function getPasskey(publicKey: Record<string, unknown>): Promise<Record<string, unknown>> {
  const options = requestOptionsFromJson(publicKey);
  const cred = (await navigator.credentials.get({ publicKey: options })) as PublicKeyCredential | null;
  if (!cred) {
    throw new Error('webauthn_cancelled');
  }
  return credentialToJson(cred);
}
