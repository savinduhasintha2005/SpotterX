import { Injectable } from "@angular/core";
import { HttpClient } from "@angular/common/http";
import {
  EMPTY,
  Observable,
  expand,
  finalize,
  map,
  reduce,
  shareReplay,
} from "rxjs";
import { PageResult } from "../models/models";

@Injectable({ providedIn: "root" })
export class ApiService {
  // The development proxy sends /api requests to FastAPI on port 8000.
  private baseUrl = "/api/v1";
  private pending = new Map<string, Observable<unknown>>();

  constructor(private http: HttpClient) {}

  get<T>(path: string): Observable<T> {
    const existing = this.pending.get(path);
    if (existing) return existing as Observable<T>;
    const request = this.http.get<T>(this.baseUrl + path).pipe(
      finalize(() => {
        if (this.pending.get(path) === request) this.pending.delete(path);
      }),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
    this.pending.set(path, request);
    return request;
  }

  // For selectors and exports that must include every page. Normal tables
  // still fetch a single page so opening them stays quick for large gyms.
  all<T>(path: string, limit = 100): Observable<T[]> {
    const page = (offset: number) =>
      this.get<PageResult<T>>(
        `${path}${path.includes("?") ? "&" : "?"}limit=${limit}&offset=${offset}`,
      ).pipe(map((result) => ({ ...result, offset })));
    return page(0).pipe(
      expand((result) =>
        result.items.length &&
        result.offset + result.items.length < result.total
          ? page(result.offset + result.items.length)
          : EMPTY,
      ),
      reduce((items, result) => {
        items.push(...result.items);
        return items;
      }, [] as T[]),
    );
  }

  clearPending(): void {
    this.pending.clear();
  }

  post<T>(path: string, data: unknown): Observable<T> {
    this.clearPending();
    return this.http.post<T>(this.baseUrl + path, data);
  }

  patch<T>(path: string, data: unknown): Observable<T> {
    this.clearPending();
    return this.http.patch<T>(this.baseUrl + path, data);
  }

  delete<T>(path: string): Observable<T> {
    this.clearPending();
    return this.http.delete<T>(this.baseUrl + path);
  }

  put<T>(path: string, data: unknown): Observable<T> {
    this.clearPending();
    return this.http.put<T>(this.baseUrl + path, data);
  }
}
