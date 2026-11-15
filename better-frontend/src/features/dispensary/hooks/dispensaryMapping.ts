import { RequestDetail, RequestItemDetail, InventoryItem } from '@/lib/dispensaryApi';
import { WorkspacePrescription, WorkspaceMedicine, FulfillmentStatus, RequestStatus } from '../types';

export function normalizeForm(form?: string | null): WorkspaceMedicine['form'] {
  const f = form?.toLowerCase() || '';
  if (f.includes('cap')) return 'Capsule';
  if (f.includes('syr') || f.includes('liq')) return 'Syrup';
  if (f.includes('inh')) return 'Inhaler';
  if (f.includes('inj')) return 'Injection';
  return 'Tablet';
}

export function mapStatus(status?: string | null): FulfillmentStatus {
  const s = status?.toUpperCase() || '';
  if (s === 'AVAILABLE' || s === 'FULFILL') return 'AVAILABLE';
  if (s === 'PARTIAL' || s === 'PARTIALLY_AVAILABLE') return 'PARTIAL';
  if (s === 'UNAVAILABLE') return 'UNAVAILABLE';
  if (s === 'SUBSTITUTE' || s === 'SUBSTITUTED') return 'SUBSTITUTED';
  return 'AVAILABLE';
}

function normSalt(name?: string | null): string {
  const raw = (name || '').trim().toLowerCase().replace(/\s+/g, ' ');
  return raw === 'paracetamol' || raw === 'pcm' ? 'acetaminophen' : raw;
}

function normStrength(strength?: string | null): string {
  return (strength || '').toLowerCase().replace(/\s+/g, '');
}

function isClinicalMatch(item: RequestItemDetail, inv: InventoryItem): boolean {
  const s1 = normSalt(item.generic_name);
  const s2 = normSalt(inv.generic_name);
  if (!s1 || !s2 || s1 !== s2) return false;

  const st1 = normStrength(item.strength);
  const st2 = normStrength(inv.strength);
  if (st1 && st2 && st1 !== st2) return false;

  const f1 = item.form?.toUpperCase() || '';
  const f2 = inv.form?.toUpperCase() || '';
  if (f1 && f2 && f1 !== f2) return false;
  return true;
}

function resolveInventoryAndSubstitute(item: RequestItemDetail, invMap: Map<number, InventoryItem>) {
  const exactInv = item.medicine_id ? invMap.get(item.medicine_id) : undefined;
  const equivList = item.generic_name
    ? Array.from(invMap.values()).filter((inv) => isClinicalMatch(item, inv) && inv.available_quantity > 0)
    : [];

  const targetBrand = (item.brand_name || '').trim().toLowerCase();
  const duplicateSkuInv = equivList.find(
    (inv) => targetBrand && (inv.brand_name || '').trim().toLowerCase() === targetBrand
  );
  const primaryInv = (exactInv && exactInv.available_quantity > 0 ? exactInv : duplicateSkuInv) ?? exactInv;

  const subFromId = item.suggested_substitute_id ? invMap.get(item.suggested_substitute_id) : undefined;
  const altInv = subFromId && subFromId.available_quantity > 0
    ? subFromId
    : equivList.find((inv) => inv.medicine_id !== primaryInv?.medicine_id);

  const substituteAlternative = altInv
    ? {
        name: altInv.brand_name || altInv.generic_name,
        form: normalizeForm(altInv.form),
        rack: 'In Stock',
        inStock: altInv.available_quantity,
        salt: [altInv.generic_name, altInv.strength].filter(Boolean).join(' '),
      }
    : undefined;

  return { primaryInv, substituteAlternative };
}

export function mapDetailToWorkspace(d: RequestDetail, invMap: Map<number, InventoryItem>): WorkspacePrescription {
  const medicines: WorkspaceMedicine[] = (d.items || []).map((item) => {
    const { primaryInv, substituteAlternative } = resolveInventoryAndSubstitute(item, invMap);
    const inStock = primaryInv
      ? primaryInv.available_quantity
      : (item.availability_status === 'AVAILABLE' ? Math.max(item.required_quantity * 3, 25) : 0);

    return {
      id: String(item.item_id),
      medicineId: item.medicine_id ?? undefined,
      name: item.brand_name || item.generic_name || item.prescribed_medicine_name || 'Medicine',
      strength: item.strength || '500 mg',
      form: normalizeForm(item.form),
      genericName: item.generic_name ?? undefined,
      brandName: item.brand_name ?? undefined,
      saltComposition: [item.generic_name, item.strength].filter(Boolean).join(' ') || undefined,
      prescribedQuantity: item.required_quantity || 10,
      inStockQuantity: inStock,
      status: mapStatus(item.availability_status),
      dispensedQuantity: item.dispensed_quantity ?? undefined,
      dosageInstructions: item.dosage || item.instructions || undefined,
      substituteAlternative,
    };
  });

  const initials = (d.patient_name || 'Patient')
    .split(' ')
    .filter(Boolean)
    .map((w) => w[0]?.toUpperCase())
    .slice(0, 2)
    .join('') || 'PT';

  let calculatedAge = 28;
  if (d.patient_dob) {
    const dob = new Date(d.patient_dob);
    if (!isNaN(dob.getTime())) {
      const diff = Date.now() - dob.getTime();
      calculatedAge = Math.max(1, Math.floor(diff / (1000 * 60 * 60 * 24 * 365.25)));
    }
  }

  const rawGender = ((d as unknown as { patient_gender?: string }).patient_gender || '').toLowerCase();
  const gender: 'Male' | 'Female' | 'Other' =
    rawGender === 'female' || rawGender === 'f' ? 'Female' : (rawGender === 'male' || rawGender === 'm' ? 'Male' : 'Other');

  return {
    id: String(d.request_id),
    rxNumber: d.prescription_id ? `RX-2026-${d.prescription_id}` : `REQ-${d.request_id}`,
    patientName: d.patient_name || 'Patient',
    patientInitials: initials,
    patientAge: calculatedAge,
    patientGender: gender,
    date: new Date(d.created_at || Date.now()).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }),
    doctorName: d.doctor_name || 'Attending Physician',
    doctorSpecialty: d.doctor_specialty || 'Clinical Practice',
    diagnosis: d.diagnosis || 'Prescribed Therapy',
    notes: d.prescription_notes || d.notes || 'Take as prescribed.',
    status: (d.status?.toUpperCase() as RequestStatus) || 'PENDING',
    timeAgo: 'Just now',
    createdAt: d.created_at,
    priority: d.status === 'PENDING' ? 'URGENT' : 'NORMAL',
    medicines,
    hasAlert: medicines.some((m) => m.status === 'UNAVAILABLE' || m.status === 'PARTIAL'),
    pickupCode: d.pickup_code || undefined,
  };
}
