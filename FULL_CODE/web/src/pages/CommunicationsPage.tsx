import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowDownLeft, ArrowUpRight, MessageCircle, RefreshCw, Send, Tag } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/ui/Toast';
import { api, getErrorMessage } from '../lib/api';
import type {
  CommunicationFacility,
  CommunicationTagOption,
  CommunicationTagType,
  FacilityMessage,
} from '../types';

const formatMessageDate = (value: string) =>
  new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value));

export const CommunicationsPage: React.FC = () => {
  const { facility } = useAuth();
  const { error: toastError, success } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const [partners, setPartners] = useState<CommunicationFacility[]>([]);
  const [messages, setMessages] = useState<FacilityMessage[]>([]);
  const [unreadByFacility, setUnreadByFacility] = useState<Record<string, number>>({});
  const [unreadCount, setUnreadCount] = useState(0);
  const [selectedFacilityId, setSelectedFacilityId] = useState(searchParams.get('facility') || '');
  const [isLoading, setIsLoading] = useState(true);
  const [body, setBody] = useState('');
  const [tagType, setTagType] = useState<CommunicationTagType | ''>('');
  const [tagSearch, setTagSearch] = useState('');
  const [tagOptions, setTagOptions] = useState<CommunicationTagOption[]>([]);
  const [selectedTagId, setSelectedTagId] = useState('');
  const [isSearchingTags, setIsSearchingTags] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const skipNextLoad = useRef(false);

  const selectedFacility = useMemo(
    () => partners.find((partner) => partner.id === selectedFacilityId) || null,
    [partners, selectedFacilityId],
  );

  const loadMessages = useCallback(
    async (partnerId = selectedFacilityId) => {
      try {
        const result = await api.getCommunications(partnerId || undefined);
        setPartners(result.facilities);
        setMessages(result.messages);
        setUnreadCount(result.unread_count);
        setUnreadByFacility(result.unread_by_facility);

        if (result.facilities.length === 0) {
          setSelectedFacilityId('');
          return;
        }
        const activeFacilityId = result.active_facility_id || result.facilities[0].id;
        if (activeFacilityId !== selectedFacilityId) {
          skipNextLoad.current = true;
          setSelectedFacilityId(activeFacilityId);
        }
      } catch (error: unknown) {
        toastError(getErrorMessage(error, 'Unable to load facility messages'));
      } finally {
        setIsLoading(false);
      }
    },
    [selectedFacilityId, toastError],
  );

  useEffect(() => {
    if (skipNextLoad.current) {
      skipNextLoad.current = false;
    } else {
      void loadMessages();
    }
    const timer = window.setInterval(() => void loadMessages(), 30000);
    return () => window.clearInterval(timer);
  }, [loadMessages]);

  useEffect(() => {
    if (selectedFacilityId) {
      setSearchParams({ facility: selectedFacilityId }, { replace: true });
    } else {
      setSearchParams({}, { replace: true });
    }
  }, [selectedFacilityId, setSearchParams]);

  useEffect(() => {
    setTagOptions([]);
    setSelectedTagId('');
    if (!selectedFacilityId || !tagType || tagSearch.trim().length < 2) return;

    let active = true;
    setIsSearchingTags(true);
    const timer = window.setTimeout(async () => {
      try {
        const results = await api.getCommunicationTagOptions(
          selectedFacilityId,
          tagType,
          tagSearch.trim(),
        );
        if (active) setTagOptions(results);
      } catch (error: unknown) {
        if (active) toastError(getErrorMessage(error, 'Unable to search shared records'));
      } finally {
        if (active) setIsSearchingTags(false);
      }
    }, 250);

    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [selectedFacilityId, tagSearch, tagType, toastError]);

  const handleSelectPartner = (partnerId: string) => {
    setSelectedFacilityId(partnerId);
    setMessages([]);
  };

  const handleMarkRead = async (message: FacilityMessage) => {
    if (message.is_mine || message.is_read) return;
    try {
      await api.markFacilityMessageRead(message.id);
      setMessages((current) =>
        current.map((item) => (item.id === message.id ? { ...item, is_read: true } : item)),
      );
      setUnreadCount((count) => Math.max(0, count - 1));
      setUnreadByFacility((counts) => ({
        ...counts,
        [message.sender_facility_id]: Math.max(0, (counts[message.sender_facility_id] || 0) - 1),
      }));
    } catch (error: unknown) {
      toastError(getErrorMessage(error, 'Unable to mark the message as read'));
    }
  };

  const handleSend = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!selectedFacilityId || !body.trim()) return;
    setIsSending(true);
    try {
      await api.sendFacilityMessage({
        facility_id: selectedFacilityId,
        body: body.trim(),
        ...(tagType && selectedTagId ? { tag_type: tagType, tag_id: selectedTagId } : {}),
      });
      setBody('');
      setTagType('');
      setTagSearch('');
      setSelectedTagId('');
      setTagOptions([]);
      success(`Message sent to ${selectedFacility?.name || 'facility'}`);
      await loadMessages(selectedFacilityId);
    } catch (error: unknown) {
      toastError(getErrorMessage(error, 'Unable to send your message'));
    } finally {
      setIsSending(false);
    }
  };

  const tagHref = (message: FacilityMessage) => {
    if (message.tag_type === 'STAFF') {
      return `/app/staff?search=${encodeURIComponent(message.tag_id)}`;
    }
    return `/app/registers?record=${encodeURIComponent(message.tag_id)}`;
  };

  const handleMessageClick = (message: FacilityMessage) => {
    void handleMarkRead(message);
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-10">
      <header className="flex flex-col gap-3 border-b border-slate-200 pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="mb-1 text-[11px] font-extrabold uppercase tracking-widest text-blue-600">
            PHC and Sub-Centre Network
          </div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
            <MessageCircle className="h-7 w-7 text-blue-600" />
            Facility messages
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Send updates to approved partner facilities and link shared staff or patient records.
          </p>
        </div>
        <div className="text-xs font-semibold text-slate-500">
          {unreadCount} unread {unreadCount === 1 ? 'message' : 'messages'}
        </div>
      </header>

      <div className="grid gap-5 lg:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-extrabold text-slate-800">Partner facilities</h2>
            <button
              type="button"
              onClick={() => void loadMessages()}
              disabled={isLoading}
              aria-label="Refresh messages"
              className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-blue-600 disabled:opacity-50"
            >
              <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
            </button>
          </div>
          {partners.length > 0 ? (
            <div className="space-y-2">
              {partners.map((partner) => (
                <button
                  type="button"
                  key={partner.id}
                  onClick={() => handleSelectPartner(partner.id)}
                  className={`flex w-full items-center justify-between gap-3 rounded-xl border p-3 text-left transition ${
                    selectedFacilityId === partner.id
                      ? 'border-blue-200 bg-blue-50 text-blue-900'
                      : 'border-slate-100 bg-white text-slate-700 hover:border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  <span className="min-w-0">
                    <span className="block truncate text-xs font-bold">{partner.name}</span>
                    <span className="mt-1 block text-[10px] font-medium text-slate-500">
                      {partner.facility_type === 'PHC' ? 'Primary Health Centre' : 'Sub-Centre'} ·{' '}
                      {partner.code}
                    </span>
                  </span>
                  {(unreadByFacility[partner.id] || 0) > 0 && (
                    <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-blue-600 px-2 text-[10px] font-extrabold text-white">
                      {unreadByFacility[partner.id]}
                    </span>
                  )}
                </button>
              ))}
            </div>
          ) : isLoading ? (
            <div className="py-8 text-center text-xs text-slate-500">
              Loading partner facilities…
            </div>
          ) : (
            <div className="rounded-xl bg-slate-50 p-4 text-xs leading-relaxed text-slate-600">
              No approved partner facility is connected yet. Complete an affiliation in{' '}
              <Link className="font-bold text-blue-700 hover:underline" to="/app/affiliations">
                Affiliations
              </Link>{' '}
              to start messaging.
            </div>
          )}
        </aside>

        <section className="flex min-h-[620px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          {selectedFacility ? (
            <>
              <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
                <div>
                  <h2 className="text-sm font-extrabold text-slate-900">{selectedFacility.name}</h2>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Secure facility-to-facility conversation
                  </p>
                </div>
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-[10px] font-bold text-emerald-700">
                  Approved link
                </span>
              </div>

              <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50/70 p-4 sm:p-5">
                {messages.length === 0 && !isLoading ? (
                  <div className="flex h-full min-h-48 flex-col items-center justify-center text-center">
                    <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
                      <MessageCircle className="h-5 w-5" />
                    </div>
                    <p className="text-sm font-bold text-slate-800">Start the conversation</p>
                    <p className="mt-1 max-w-sm text-xs text-slate-500">
                      Share a coordination update or tag a staff member or shared health record.
                    </p>
                  </div>
                ) : (
                  messages.map((message) => (
                    <article
                      key={message.id}
                      onClick={() => handleMessageClick(message)}
                      className={`max-w-[92%] rounded-2xl border p-3.5 shadow-sm sm:max-w-[80%] ${
                        message.is_mine
                          ? 'ml-auto border-blue-100 bg-blue-50'
                          : 'mr-auto border-slate-200 bg-white'
                      }`}
                    >
                      <div className="mb-2 flex items-center justify-between gap-4">
                        <span className="flex min-w-0 items-center gap-1.5 truncate text-[10px] font-extrabold uppercase tracking-wide text-slate-600">
                          {message.is_mine ? (
                            <ArrowUpRight className="h-3.5 w-3.5 text-blue-600" />
                          ) : (
                            <ArrowDownLeft className="h-3.5 w-3.5 text-emerald-600" />
                          )}
                          {message.is_mine
                            ? `You · ${facility?.name || 'Facility'}`
                            : message.sender_name}
                        </span>
                        <time className="shrink-0 text-[10px] text-slate-400">
                          {formatMessageDate(message.created_at)}
                        </time>
                      </div>
                      <p className="whitespace-pre-wrap break-words text-xs leading-relaxed text-slate-800">
                        {message.body}
                      </p>
                      {message.tag_type && (
                        <Link
                          to={tagHref(message)}
                          onClick={(event) => {
                            event.stopPropagation();
                            void handleMarkRead(message);
                          }}
                          className="mt-3 flex items-center gap-2 rounded-xl border border-blue-100 bg-white/80 p-2.5 text-left hover:border-blue-300 hover:bg-white"
                        >
                          <Tag className="h-4 w-4 shrink-0 text-blue-600" />
                          <span className="min-w-0">
                            <span className="block text-[9px] font-bold uppercase tracking-wider text-slate-400">
                              {message.tag_type === 'STAFF'
                                ? 'Tagged staff member'
                                : 'Tagged patient record'}
                            </span>
                            <span className="block truncate text-xs font-bold text-blue-700">
                              {message.tag_label}
                            </span>
                          </span>
                          <span className="ml-auto shrink-0 text-[10px] font-bold text-blue-600">
                            Open
                          </span>
                        </Link>
                      )}
                      {!message.is_mine && !message.is_read && (
                        <div className="mt-2 text-right text-[9px] font-bold uppercase tracking-wide text-blue-600">
                          Unread
                        </div>
                      )}
                    </article>
                  ))
                )}
              </div>

              <form
                onSubmit={handleSend}
                className="space-y-3 border-t border-slate-100 p-4 sm:p-5"
              >
                <label className="block">
                  <span className="mb-1.5 block text-[10px] font-bold uppercase tracking-wide text-slate-500">
                    Attach a shared person or record (optional)
                  </span>
                  <select
                    value={tagType}
                    onChange={(event) => {
                      setTagType(event.target.value as CommunicationTagType | '');
                      setTagSearch('');
                      setTagOptions([]);
                      setSelectedTagId('');
                    }}
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs font-semibold text-slate-700 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100 sm:max-w-xs"
                  >
                    <option value="">No tag</option>
                    <option value="STAFF">ASHA / staff member</option>
                    <option value="PATIENT">Patient health record</option>
                  </select>
                </label>

                {tagType && (
                  <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
                    <input
                      type="search"
                      value={tagSearch}
                      onChange={(event) => {
                        setTagSearch(event.target.value);
                        setSelectedTagId('');
                      }}
                      placeholder={`Search shared ${tagType === 'STAFF' ? 'staff' : 'patient records'}…`}
                      className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-xs outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                    />
                    <select
                      value={selectedTagId}
                      onChange={(event) => setSelectedTagId(event.target.value)}
                      disabled={tagSearch.trim().length < 2 || isSearchingTags}
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-50"
                    >
                      <option value="">
                        {isSearchingTags
                          ? 'Searching…'
                          : tagSearch.trim().length < 2
                            ? 'Type at least 2 characters'
                            : tagOptions.length
                              ? 'Choose a person or record'
                              : 'No shared matches'}
                      </option>
                      {tagOptions.map((option) => (
                        <option key={option.id} value={option.id}>
                          {option.label}
                          {option.village ? ` · ${option.village}` : ''}
                          {` · ${option.id}`}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="flex flex-col gap-2 sm:flex-row">
                  <textarea
                    value={body}
                    onChange={(event) => setBody(event.target.value)}
                    required
                    maxLength={5000}
                    rows={3}
                    placeholder="Write a coordination message…"
                    aria-label="Message"
                    className="min-h-20 flex-1 resize-y rounded-xl border border-slate-200 px-3.5 py-3 text-xs leading-relaxed outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100"
                  />
                  <button
                    type="submit"
                    disabled={isSending || !body.trim() || Boolean(tagType && !selectedTagId)}
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-3 text-xs font-extrabold text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300 sm:self-end"
                  >
                    <Send className="h-4 w-4" />
                    {isSending ? 'Sending…' : 'Send message'}
                  </button>
                </div>
                <p className="text-[10px] leading-relaxed text-slate-400">
                  Messages are shared only with this approved facility. Use the record tag for
                  protected patient details rather than copying sensitive information into chat.
                </p>
              </form>
            </>
          ) : (
            <div className="flex flex-1 items-center justify-center p-8 text-center">
              <div>
                <MessageCircle className="mx-auto mb-3 h-8 w-8 text-slate-300" />
                <p className="text-sm font-bold text-slate-700">
                  {isLoading ? 'Loading conversations…' : 'No partner facility selected'}
                </p>
                {!isLoading && partners.length === 0 && (
                  <p className="mt-1 text-xs text-slate-500">
                    Connect an approved partner to start sending messages.
                  </p>
                )}
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  );
};

export default CommunicationsPage;
